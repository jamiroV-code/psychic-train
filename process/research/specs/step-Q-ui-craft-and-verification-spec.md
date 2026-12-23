---
name: research:step-Q-ui-craft-and-verification-spec
description: "Step Q SPEC of the quant-platform roadmap, between the last feature step and the cleanup: every page shows its answer first, one shared page frame, controls sorted by what they change, all 91 flaws of the live audit with a verdict and a place, and a verification pass with three made-up stories that finds the bugs the single steps cannot see. Measured on main and on the live audit, tried on a running copy, with exit gates that are each proven by a planted mistake."
keywords: step q, ui craft, live audit, first screen budget, page frame, status line, control bar, more panel, question controls, method controls, navigation groups, cointegration label, dusk plots, chart theme, shared formatter, visible promises, real-size test data, made-up stories, fault story, stand-in for hyperliquid, follow a number, playwright in ci, unrun specs, schemathesis, mutmut, memory soak, defect list, planted mistake, d-51
date: 23-12-26
revision: r3.1 (23-12-26). r3 with the five patches of a second outside review; every part of them was tried or looked up first (section (j)). Replaces r3, r2 and r1
status: FINAL. Approved by the owner on 23-12-26, with D-51 and with A on all seven questions (section (m)). No PLAN and no code before the owner says go. The early part runs before Step 3, the rest after Step 11 and Step 12C and before Step C.
---

# Step Q: UI craft and verification

## Summary

Step Q is the last building step of the big upgrade. It comes after the last feature (Step 11, and part 12C of Step 12) and before Step C,
the cleanup. It adds no feature, no data source and no new calculation. It does two things:

1. **Every page shows its answer first.** Today the pages show their status, their settings and their explanations first.
2. **It finds and fixes the bugs that the tests of the single steps cannot see:** bugs between two steps, bugs that only show with real data
   or on a real screen, and bugs in tests that nobody runs.

This is one spec made from four sources: the spec of an outside agent (variant 1), our own first version (variant 2, called r1), the owner's
research, and the owner's audit of the live site of 22-12-26. An outside agent then reviewed the merged text twice (r2 and r3). Both reviews
are worked in. Section (j) says what came from where, what was left out, and why.

**Why both are needed, in facts from today's site** (section (a)):

- **The pages do not start with their data.** On the live site at 1440 x 900, one of the 17 measured views (`/pairs`) begins its main chart
  or table within the first 300 px. On `/perp` it begins at 867 px, so the chart is practically off the screen. In a trial on a running
  copy, one shared page frame plus some folding brought all 17 within the new budget, on a wide window, a small one and a phone.
- **The live audit lists 91 flaws.** Each one was checked against its picture and the code: 71 are real, 15 are partly right, 4 were made
  that way on purpose and 1 is not real. Appendix A gives all 91 a verdict, a fix and a place in this step.
- **Some numbers can be misread.** `/bitcoin-context` prints in the language of the browser. On the owner's screen it says "841,644277"
  where 841.6 is meant, beside "+0.962" in English. `/pairs` prints two columns as one number: "0.000330.040".
- **Approved rules pass on the test data and fail on the site.** "No Pair Trading tab is higher than 6,000 px" is an approved rule. It is
  tested on the test data, with 22 coins, and green. On the live site, with 69 coins, Headlines is 7,049 px and Coverage 6,665 px high.
- **Some approved things were never built, and no test noticed.** The co-movement matrix should show the names of the coins. It has none.
- **Six of the 30 browser test files never ran.** One of them guards decision D-33. It had been failing since 10-12-26 without anyone seeing
  it. That one runs again since 23-12-26 (PR 355, together with two errors of the API). The other five still do not.
- **A green test can hide a dead button.** "Anchor here" on the Pair page has its own test, and the test passes. With a real mouse the
  button does nothing: the test clicks faster than a hand can.
- **Seven gaps between approved steps, found while writing this spec.** Six of them are closed since 23-12-26. Pair Trading can store and
  read its CoinGecko values on Windows only, and the site moves to a Linux laptop in row 8 of the build order (F28). Trading rules may rest
  on two kinds of proof, and for one of them no spec said how the order program checks it (F31). The results of Step 10's trial mode with
  live prices ("shadow") could never reach `/portfolio`, because no message for them was defined (F29). The exchange library of Step 10
  lacks settings that its documentation promises, and sends orders by a way that the safety test of Step 10 did not watch (F32). Two steps
  worked out the cost of an order under one name with two formulas (F33). And the order program did not know the words that Step R brings
  for the state of a source, so it would have taken every healthy source for a failed one (F35). The specs of those steps now answer all
  six. The seventh came up with the second review: the filter that should keep the trading key out of the logs would not see a single line
  that the exchange library writes (F32). Since 23-12-26 the specs of Steps 10 and 11 have a filter that does, and say what it must survive (F37).
  Step Q tests six of the seven in its made-up stories (section (e)).

| Phase | What | PRs, about |
|---|---|---|
| Early part | **Before Step 3** (agreed, Q-D4). Browser tests repaired and running in CI, because Steps 3 and 4 rely on them; and the bugs on today's site that show something wrong | 8 |
| Q-0 | Measure the finished site; list every control, number and approved promise; test data of real size; open the defect list | 3 |
| Q-1 | Cheap automatic checks: undefined names, hooks, API contract, craft rules | 2 |
| Q-2 | Shared parts and one page frame, tried on three pages first | 5 |
| Q-3 | The other pages, in the order of the owner's previews. One commit per page, so that one page can be taken back alone | 7 |
| Q-4 | Deep checks: three made-up stories through all steps, follow a number, broken-data states, time, parallel use, real files, test strength | 5 |
| Q-5 | Fix what is left, one read-only run on the live site, outside review, close | 2 |

**What the owner still has to do:** say go for each plan, look at six sets of before and after pictures, say yes to three short runs on the
laptop at the end, read one final list, and merge the PRs, or let the agents merge what passed all gates, as the standing permission in
`CLAUDE.md` already allows. **Cost:** 0 USD. GitHub's standard machines are free for a public repository, and no step calls a paid model. It
does cost agent time: about 32 PRs, most of them small.

**Ends when:** nothing is open that is wrong or broken, every smaller defect is repaired or accepted by the owner by name, every page is
within its budget or has a value the owner accepted, and every gate of section (g) has passed. New wishes go to the backlog, not into Step
Q.

## How to read this spec

The owner needs this summary, the first table of section (a), the table "Approved places that would change" in section (c), and section (m).
Sections (b) to (h) are for whoever builds or checks it. Section (n) explains the terms and the older decisions, so the file can be read
without the other documents. The package beside it holds the evidence (scripts, raw numbers, pictures), both outside reviews with a verdict
per point, and the upgrade's spec set (revision 6, with the documents that changed on 23-12-26 in their new state). The audit itself is not
in the package, because it shows the owner's live site. Appendix A names all its flaws.

**Settled, please do not reopen:** data and no verdicts on monitoring pages (D-2, D-40); `/portfolio` changes no orders, and its only
control over the trading program is the kill request of part 12C (D-47); 0 USD budget; no scheduled GitHub jobs (D-36); no code formatter
(D-50); the 77 frozen functions of the Pair Trading Timeline; the shapes of its marks; the seven answers of section (m), the six Pair
Trading tabs among them.

**Most useful form for a finding:** which section, what is wrong, how you know (file, command or source), what to do instead, and how
serious it is.

**What this spec could not check:** Steps 1 to 12 are not built. Everything about their pages comes from their specs, not from running code.
Q-0 measures again when they exist, and its numbers replace the ones here. The author did not open the live site; live numbers and pictures
come from the audit.

## (a) Facts, measured on `main` 4c576136 on 22 and 23-12-26

"Test data" means a production build of the site with the seeded data of the browser tests, all collectors off, in Chromium. "Live" means
the owner's audit, made on 22-12-26 with a browser on the real site. "Trial" means the same running copy, on which rows were folded,
shortened and moved with CSS and a small script, to see what the frame of section (b) and the changes of section (c) give. Scripts, raw
numbers and pictures are in the evidence folder.

On 23-12-26 `main` moved on to `f6bd9a94`, in three steps. PR 354 is about collecting news and Reddit posts and touches nothing named here.
PR 355 repairs three of the faults below: F14, F15 and the D-33 guard of F18. PR 356 changes how `api/data/cache.py` asks for its files; F34
was measured again with that and is the same. The facts stay here as they were measured. The lists of work leave out what is repaired.

### Where the data starts

The table gives the distance in px from the top of the page to the top of the main surface itself: the plot, table or list that answers the
page's question, without the title or the box around it. "Today" is the test data, "trial" stands in bold.

| View | Its main surface | Live, 1440 | 1440: today / trial | 1024: today / trial | Phone: today / trial | Quant Mode, 1440: today / trial |
|---|---|---|---|---|---|---|
| `/perp` | Price pane | 867 | 890 / **252** | 909 / **252** | 1555 / **300** | - |
| Pair Trading, Timeline | Timetable | 775 | 774 / **202** | 1082 / **210** | 2101 / **258** | 606 / **174** |
| `/onchain` | Comparison chart | 717 | 772 / **300** | 992 / **300** | 1643 / **344** | - |
| `/system` | Table of datasets | 795 | 766 / **253** | 960 / **253** | 1585 / **344** | - |
| Home | Direction instrument | 655 | 689 / **216** | 759 / **208** | 1089 / **312** | - |
| Pair Trading, Pairs | Table | 618 | 517 / **300** | 655 / **375** | 1513 / **353** | 396 / **244** |
| Pair Trading, Co-movement | Matrix | 513 | 517 / **329** | 655 / **347** | 1493 / **401** | 396 / **273** |
| Pair Trading, Headlines | First item | 518 | 505 / **326** | 614 / **326** | 1331 / **340** | 385 / **262** |
| `/equities` | First share chart | 463 | 486 / **244** | 528 / **244** | 996 / **298** | - |
| Pair Trading, Screen | Returns chart | 441 | 423 / **287** | 522 / **321** | 1250 / **319** | 303 / **231** |
| Pair Trading, Pair page | Ratio chart | 424 | 423 / **287** | 545 / **345** | 1249 / **307** | 302 / **231** |
| `/screener` | First coin chart | 398 | 421 / **217** | 440 / **217** | 759 / **271** | - |
| `/regime` | Net liquidity chart | 423 | 418 / **237** | 578 / **356** | 1057 / **303** | - |
| `/pairs/[a]/[b]` | Spread chart | 361 | 397 / **254** | 439 / **278** | 722 / **395** | - |
| Pair Trading, Conditions | Numbers | 391 | 395 / **259** | 459 / **259** | 1089 / **273** | 274 / **203** |
| Pair Trading, Coverage | Table | 380 | 358 / **222** | 443 / **243** | 1072 / **257** | 237 / **166** |
| `/pairs` | Table | 287 | 307 / **164** | 326 / **164** | 625 / **298** | - |

The budget of section (b) is 300, 360 and 400 px for the three widths, and 330, 400 and 450 for Pair Trading; in Quant Mode 280 and 310.
Quant Mode exists on Pair Trading only today. `/narrative` (chart at 422 live) and `/bitcoin-context` (score at 318, chart at 1,095 live)
are empty in the test data, so they were not part of the trial. On `/onchain` the line "Stale data: Optimism" stays in the trial; without it
the chart starts at 239, 239 and 283 px.

**What the trial shows.** The frame alone brings 9 of 17 views within the budget at 1440 px, 9 at 1024 px and 2 on the phone. With the
changes that section (c) names page by page, all 17 are within it at all three widths, and all 8 in Quant Mode, where 4 are today. So the
frame is needed, and it is not enough.

**What it does not show.** It is not a design. The lists and sheets behind the new buttons do not exist yet, and a page that is really built
may come out some px higher or lower. The trial does check that no row above the data is cut off. At 1440 and 1024 px none is. On the phone
four rows scroll sideways: the market bar and the tabs of Pair Trading, the readings of `/regime` and the key of the `/onchain` chart. Three
pages are built and looked at first because of this (Q-2).

### What a person sees

| # | Fact | Source |
|---|---|---|
| F1 | **No shared frame.** Page titles have three styles (sans 28 px, serif 38 px, serif 48 px) and two left edges. Controls above the data come in seven heights from 28 to 56 px, up to three on one page. Four views draw a box in a box | Page probe |
| F2 | **Status box.** 72 to 79 px high when all is quiet, about 130 px when it reports something, on a phone 117 to 135 and about 220 px. Two of its lines are help text, on every page, on every visit | `web/components/screener/FreshnessStrip.tsx:176-188` |
| F3 | **The warning is always on.** In the audit, Pair Trading, Regime, On-chain and System all say "Upstream provider degraded" at the same moment, with machine words behind it: "pair trading feeds:rate limited", "onchain growth:partial chain failure". Bitcoin Context, Narrative, Pairs and Equities are quiet. A warning that never goes away and does not say what is late is not read any more. And while a refresh runs, "Refreshing…" takes the place of a warning | Audit pictures; `web/lib/refresh-strip.ts:282` |
| F4 | **"API server unreachable" for two minutes after one lost request.** The page asks every 60 s. After one failed answer it waits 120 s, and shows the red text all that time although the server is fine. An answer that takes longer than 10 s counts as failed. This explains the audit's picture of Home | Repeated on the running copy: text still there at 115 s, gone at 125 s; `web/lib/live-poll.ts:29-33, 274` |
| F5 | **Numbers without one rule.** `/bitcoin-context` uses the language of the browser. Elsewhere: "-0.0%", "4.000e-4" for funding (the sum of that day's payments, 0.04 %), "0.4646994 annualized fraction" for volatility, "0.00% of circulating supply" for a real unlock, US dates ("12/20") on Narrative. There are 142 direct calls to number functions in 56 files, tests and the four small format files not counted | `web/components/bitcoin-context/BitcoinContext.tsx:13, 165, 176`; count script |
| F6 | **`/regime` seems to contradict itself.** Five of six inputs say "no value as of 2026-12-22" beside an index with "coverage 100%". Both follow their own rule: the cells show only the exact day, the index uses the latest value of each input as long as it is fresh enough. The page never says so | `web/components/regime/Readout.tsx:31-36`; `api/analytics/regime/components.py`, `build_reproduced` |
| F7 | **Old answer under new settings.** In the Pairs tab the reader chooses 30 coins and the table keeps saying "1 pair of 2 coins" until the answer comes. With an answer delayed by 5 s there is no sign that anything is loading. The audit took this for a dead button | Repeated on the running copy |
| F8 | **The Pair page runs off the screen after a turn of the phone or a resize.** From 812 to 375 px wide the page is 207 px too wide, and the chart keeps its old size. From 1440 to 1200 px the chart stays 799 px where 637 fit. A reload repairs it. Nothing tests a change of width | Repeated on the running copy |
| F9 | **The key of the Timeline draws other signs than the Timeline.** A protocol release is a hexagon in the chart and a rounded square in the key. An official notice is a stem with a round cap in the chart and a small circle in the key, like "listing" and "scheduled" | `web/app/pair-trading/pair-trading.css:667-720`; `web/components/pair-trading/timeline/MarkDefs.tsx` |
| F10 | **Phone.** The menu takes 112 px and scrolls sideways; on five pages the current page is outside the visible part. The "Quant mode" button shows but does nothing below 1024 px. On Pair Trading Screen 128 of 129 controls are smaller than 44 px. At 320 px wide `/narrative` is 34 px too wide | Page probe |
| F11 | **Dusk.** The menu stays light, the plots of `/regime`, `/perp`, `/onchain` and the dial on Home stay bright, and sliders are the browser's blue. Dark plots exist only on the comparison boards and in Pair Trading | `web/app/globals.css`, `data-board-surface` |
| F12 | **Text over text outside Pair Trading.** `/onchain`: "0" printed over "Oct '25". `/screener` at 1440: "3.1k" over "09 Nov". Home: a line through the words under the dial | Detector of `pair-trading-layout.spec.ts`, run on 11 other pages |
| F13 | **Very long pages, live.** Headlines 7,049 px, Coverage 6,665, `/system` 6,446, `/bitcoin-context` 4,202, `/pairs` 3,895. On a phone Pair Trading is 6,843 px. The Screen tab has 303 buttons | Audit, page measurements |

### What is wrong below the surface

| # | Fact | Source |
|---|---|---|
| F14 | **Server error.** `GET /api/pair-trading/timeline/study?narr=abc` answers 500. The neighbouring address `/timeline/ledger?narr=abc` answers 422 with "Unknown narrative id". A saved link with a narrative that no longer exists could reach it. **Repaired on `main`** (PR 355) | Schemathesis 4.36.5, repeated by hand; `api/routers/pair_trading/timeline.py:254` |
| F15 | **Every API request writes an error to the log.** The filter that removes secrets empties the fields that uvicorn's own log line needs. Three requests gave three tracebacks of about 80 lines. On the laptop the system log is limited to 2 GB, so useful lines would be pushed out. Secrets do stay hidden. **Repaired on `main`** (PR 355) | Small test app with the repository's logging setup; `api/data/logging_config.py:27`. **Not checked on the live PC** |
| F16 | **The API's description differs from the API.** A refused request answers with a text where the schema promises a list. Of 93 operations, six have no answer model: GET `/api/direction`, `/api/direction/history`, `/api/bitcoin-context`, POST `/api/direction/config`, `/api/direction/refresh`, `/api/direction/inputs/{input_id}/reading`. Six more answer with a free form: `/api/refresh/status`, `/api/refresh/now`, `/api/equities/status`, `/api/equities/refresh`, `/api/symbols/suggest`, `/api/health`. Two are file downloads | Fuzz run of 74 operations, about 4,000 requests in 70 s; list of routes |
| F17 | **Approved, not built, not noticed.** The Pair Trading spec (12-12-26) asks for coin names on the matrix (6.8), the switch for the canvas width in the bar of the Pair page (7.7; it stands below the chart) and shell rows of one line each (4.1; there are more). No acceptance test mentions these three | Spec against the pages |

### Tests and tools

| # | Fact | Source |
|---|---|---|
| F18 | **Browser tests in no run list.** `web/playwright.config.ts` lists 23 files, a 24th has its own mode. Not listed, so never part of `pnpm test:e2e`: `narrative`, `perp`, `regime`, `pairs`, `perp-label-scope`, `collector-status`. In `perp-label-scope` the test that every page is covered fails, because `/pair-trading/timeline` never joined `route-inventory.ts`. **This file runs again on `main`** (PR 355), and since then a test in CI fails when a page is missing from that list. Step 4's gate S4-G7 expects this file "unchanged and green", and Step 3's gate S3-G5 asks for browser tests on four pages whose files are in no list | `pnpm exec playwright test` with a list of these files |
| F19 | **No browser test in CI.** `ci.yml` names the reason: a flaky screener test that must be understood first. Local reports name more. There are 30 files with 242 test definitions. Many of them run several times, for several pages or widths: the normal run has 394 tests in 23 files. It took about 43 minutes with one worker. CI takes 10 to 12 minutes today | `ci.yml`, Pair Trading reports, GitHub run times |
| F20 | **The test data hides flaws.** It has 22 coins, 3 on the screener; the site has 69, of which 14 without a price, about 2,900 events and 250 headlines a day. With the test data `/narrative` says "No baskets yet" and `/bitcoin-context` "Unavailable" | Pictures of both |
| F21 | **Static checks today.** The Ruff rules chosen in Q-1 give 80 findings, 32 of them outside tests, all harmless on reading. Two are undefined names, both in type notes that Python never runs. Blocking calls in async code: four, all in test files, none in a route. Biome, two React hook rules: 124 for missing dependencies, 0 for order. `svelte-check`: 389 errors, 129 without the "implicit any" rule; the 12 islands are plain JavaScript, so a wrong prop is not seen at all. Astral `ty`: 1,661 messages | Tools run once, nothing saved. The two names: `api/data/perp/sources/hyperliquid_funding.py:54`, `api/scripts/backfill_pytrends_history.py:206` |
| F22 | **The web types match the API well.** Of 136 names that exist on both sides about 16 differ, mostly through inheritance | Comparison script |
| F23 | **Memory of a page: no leak.** While somebody switches between two pages without a pause, the number of listeners rises for about 100 rounds and is then flat up to round 400: 821 for Pair Trading and Timeline, 441 for Screener and Pair Trading, 319 for Regime and Perp. After 35 s of rest it is the same after 10 rounds and after 210: 345, 367 and 319. The extra ones are time limits: each request of Pair Trading sets one of 30 s, and keeps it when the answer is there. The rule "after 5 warm-up rounds it may not rise" (research, variant 1) would fail this healthy site | Chromium DevTools counters; each listener traced to the line that adds it; `web/lib/api/pair-trading/client.ts:52-61` |
| F24 | **Test strength.** 366 small deliberate errors in two calculation modules: 310 noticed (85 %), 56 not. Unnoticed ones include a changed degree of freedom in a standard deviation. Only the two closest test files were run | mutmut 3.10.0, about 3.5 minutes |
| F25 | **A clutter score from pixels ranks these pages wrongly.** `/perp` has the smallest first-screen picture of the live site (104 KB) and shows 34 px of chart. `/regime`, one of the better pages, gets the worst edge density. The score rewards a first screen without data | Audit pictures; own measurement on 7 views |
| F26 | **Colours.** 36 fixed colour codes in 6 code files outside `chart-palette.ts`. Step 3 adds a second chart library that draws on a canvas and cannot read CSS colours by itself. Its spec asks for a check in Dusk (S3-G10) but does not say where the colours come from | Count script; Step 3 spec |
| F27 | **A test passes where a hand fails.** "Anchor here" on the Pair page should set the anchor to the bar under the pointer. The chart forgets that bar as soon as the pointer leaves it, so the button does nothing for a person. Its test (UI-30) is green, because it jumps from the chart to the button and clicks in the same instant. With a pause of 20 ms the same test finds no anchor | Repeated on the running copy; `web/components/pair-trading/pair/PairView.tsx:145`; `web/islands/pair-trading-ratio.svelte:71`; `web/e2e/pair-trading-pair.spec.ts:287` |
| F28 | **Works on Windows only.** Pair Trading keeps its CoinGecko values encrypted, because CoinGecko's terms ask for it, and uses a function of Windows for that. On any other system storing stops with an error, and reading answers "stored CoinGecko file unreadable". So five browser tests are skipped wherever Windows is missing, in CI too. And after the move to the Linux laptop new values could not be stored, and the archived days could not be read. The Pair Trading spec says "The ops spec owns the Linux equivalents". Until 23-12-26 the ops spec had none, and its read checks after the move did not open such a file. **Closed in the specs** (ops spec e4). The five tests stay with Step Q | `api/data/pair_trading/coingecko_store.py:37-69`, tried on Linux; `web/e2e/pair-trading-pair.spec.ts:143`, `-screen:456`, `-section:520`, `-supply:47, 86`; Pair Trading spec 9.5; ops spec e4, h3 and h5 |
| F29 | **A message that nobody had defined.** Step 10's shadow mode trades on paper with live prices and writes its simulated fills in its own ledger. Step 12C said they "arrive the same way" on `/portfolio` as real orders do. What arrives for a real order is a signed note about the order. It had no field for a fill's price, size or fee, and a note with an unknown field is refused. For real orders the fills come from Hyperliquid itself; for simulated ones nobody else knows them. **Closed in the specs on 23-12-26:** two messages of their own, one for a simulated fill and one for simulated funding, joined by the order program's own number of the order | Step 10 spec a3 (`sim_fill` rows); Step 12 spec (j), before and after |
| F30 | **Two runs of the test server do not give the same answers.** The test data is made around the moment of the run, and the server replaces the clock in four places only. Of 68 answers 23 changed within 30 seconds. A test of the Conditions tab passed, and failed a few minutes later on the same data, because a full hour had begun in between. With both programs on one standing clock, two separate runs gave 66 of 68 answers the same. What is left are a process number, the size of the log file and the times at which files were written | `time-machine` around the program that makes the test data and the one that serves it; `api/tests/comparison_e2e.py:79-99`, `api/scripts/pair_trading_seed/screen.py:158` |
| F31 | **A check that was described for one of two ways.** Rules for real orders must rest on proof: on a dossier of Step 8 that the owner approved, or directly on a report of Step 6 that clears its gate. For the dossier Step 11 says how the proof reaches the order program: as a file whose hash stands in the signed approval (b5). For a report without a dossier no spec said it. Step 9 allows such rules, and the order program may not open the store with the reports. **Closed in the specs on 23-12-26:** such a report travels the same way, as a file whose hash stands in the signed rules | Step 9 spec (a) and "Rule set"; Step 11 spec b1, b5 and its table of D-42 items; Step 1 spec, "Who opens what"; the first two before and after |
| F32 | **The exchange library is not what its documentation says.** Step 10 led its test to a stand-in through three settings. The installed version (nautilus_trader 1.231.0) has one of them. It has no call for the exchange's own dead-man's switch. And it sends orders over the stream (WebSocket), while the test "shadow mode never sends an order" watched the web address only, so it would have passed in any case. Another way to a stand-in was tried and works: the library's proxy setting and a test certificate. The stand-in then gave prices and funding and filled an order, under the testnet name and the mainnet name, and nothing left the machine. **All this is closed in the specs since 23-12-26.** **It also shows the trading key.** When its settings are turned into text (printed, logged, put into the text of an error or into JSON), the key stands there in clear. By itself the library did not do that in nine starts with a made-up key, five of them failing, with its most talkative log level. So one careless line of our own would be enough. Step 10 forbids such a line, and has a filter for the logs as a second wall. But that filter sits in Python's logging, and **not one of the library's lines goes through there** (0 of 433). They go straight to the output of the program, and from there into the log file, on the laptop into the system's journal. A filter on the whole output catches everything, up to the last words before a crash (tried on Linux). **Closed in the specs of Steps 10 and 11 on 23-12-26; built with them** | `scripts/exec/` and `raw/exec_*.txt` in the evidence; Step 10 spec X3, V4, a1 to a5, (b), E5, E6, E8; Step 11 b2, L6, L7 |
| F33 | **One name, two formulas.** Step 11 and Step 12 both work out the "implementation shortfall" of an order. They price the part that was not filled at two different moments, and Step 12 left out the side of the order, so a sale came out with the wrong sign. The same order would have had two costs, one in the report and one on `/portfolio`. **Closed in the specs on 23-12-26:** the sign stands in every term, and the last term has two names, `opportunity_at_cancel` and `opportunity_at_horizon` | Step 11 spec (c); Step 12 spec (j) and PF-G9 |
| F34 | **The server keeps a little memory at every read of a price file.** Asked for all its 65 reading addresses again and again, it holds 56 KB more after each round, steadily, over 60 rounds. The number of Python objects does not explain it. The growth lies in DuckDB, the library that reads the files: the site opens one connection per thread and keeps it for good, and each read through it leaves 0.5 KB behind, for a file of 50,000 rows 3 KB. The first screen of `/screener` needs 18 such reads. With a new connection after 200 reads the growth is gone. PR 356 changed the way the files are asked for; measured again with that, it is the same. It does no harm for some days. But the server on the PC runs until somebody restarts it, because a merge does that only when a package changed. The outside review of r2 pointed at it; we had taken it for normal. Under load the server reaches about 900 MB and stays there: three browsers that switched pages without a pause brought it to 884 MB, and the same again to 925 | `api/data/cache.py:158-168`; the bytes in use, counted inside the running server, `raw/api_mem_in_use_*.txt`; the library alone, `raw/duckdb_left_behind.txt`, and after PR 356 `raw/duckdb_left_behind_pr356.txt` |
| F35 | **Words that one step did not know.** Step R brings six new words for the state of a source. The rule of the order program that looks at them (Step 9's own rule F5) listed only today's words, and it takes an unknown word for "not reachable". So every healthy source would have counted as failed: no new position, and after 300 s everything closed and locked. That is safe, but nothing could ever have been traded. **Closed in the specs on 23-12-26:** today's words stay, the new ones stand beside them in a field of their own, and the worse of the two counts | Step 9 spec F5 and E10, Step R spec (e), before and after |
| F36 | **`/perp` gives up when the server is busy.** Some of its reads are long, and the server lets two of them run at a time. The next one is refused with "busy" (503). That is meant so, and tested. But the page takes it for a failure and never asks again. A tab that was reloaded twice within half a second stayed empty in 3 of 3 tries: no chart, only "API request failed". Of three tabs opened at the same moment, two lacked the older history or the models, both times, and still after 75 s. Of 19 views this is the only one that does it. When the page asks again after 1, 2 and 4 s, everything is there in every try. The longer the files, the longer the reads, so on the live site it is probably easier to hit (not tried) | `api/analytics/perp/series.py:29, 340`; `web/components/perp/PerpWorkbench.tsx:122-137`; `raw/perp_busy.txt`, `raw/three_tabs_all_pages.txt` |
| F37 | **The exchange library ends the whole program when its output cannot be written.** The disk of the log is full, or the program that reads the output has gone: at its next line the library ends the order program on the spot, without the orderly stop that takes back open orders. A simple filter on the output (F32) would make this more likely. It can crash. It can hang, and then a line of our own blocks the program. And on the laptop a stop reaches all processes of the service at once, so the filter would end first. **A filter that survives all of this was tried:** the program holds the reading end of the pipe as well and starts the filter again when it has gone or no longer reads; the filter ignores the stop signal, and an error while writing costs it a line and not its life. In 14 runs the program never ended because of its output, and no key came out. **Closed in the specs of Steps 10 and 11 on 23-12-26; built with them** | `scripts/exec/mask_output_stops.py` and `raw/exec_mask_output_stops.txt` (34 runs on Linux); Step 9 spec, state table ("SIGTERM"); Step 11 spec, service table ("Stop") |

**Already good, so leave it alone:** no floating tooltip over a chart anywhere. Browser console clean on 19 views in both palettes, except
one 404 on the Timeline that ends with Step 2; the live audit adds one drawing error on Screener and Equities. The menu stays in view while
scrolling, tried on 19 views in three window sizes. Nothing breaks at 1920 and 2560 px. Missing values are named, not drawn as 0.

## (b) What good looks like

### One question per page

Pages built by AI tend to copy the shape of the data: every API parameter becomes a control, every field becomes a tile. That is logical,
and hard to use. The remedy is to decide first what the page is for. Each page answers **one** question, and one element, its **main
surface**, holds the answer. The question describes data. It never asks for a conclusion (D-2). It is a rule for the builder and is not
printed on the page.

| Page | Its question | Main surface |
|---|---|---|
| `/` | What do my own confirmed readings say, and is any data late? | Direction instrument |
| `/screener` | How did each of my coins move? | Coin cards; the comparison chart comes second, as today |
| `/equities` | The same, for shares | Share cards, then the comparison chart |
| `/regime` | How is liquidity changing? | Net liquidity chart, with the row of readings above it |
| `/bitcoin-context` | Where does the long-run evidence stand, and how did it get there? | The score with its history chart |
| `/narrative` | Which narratives gain attention, and through which coins? | Attention chart |
| `/pairs` | Which pairs moved together in the stored history? | Pairs table |
| `/pairs/[a]/[b]` | How did this pair's spread behave? | Spread chart |
| `/onchain` | Which networks gain or lose active addresses? | Comparison chart |
| `/perp` | How is leverage in BTC and ETH changing? | Price pane with the first series under it |
| `/pair-trading`, Screen | What moved since my anchor date? | Returns chart, then the coin table |
| Pairs, Co-movement | How did the pairs of my set move? Which coins move together? | Scan table; matrix |
| Conditions, Headlines, Coverage | What does the whole list look like now? What was announced? Where is data missing? | Numbers with strips; list; table |
| `/pair-trading/pair` | How did this pair move, and what happened to it? | Ratio chart |
| `/pair-trading/timeline` | What happened around these coins, and when? | Timetable |
| `/system` | Which data is late, and is anything broken? | Table with the problems on top |
| `/system/operator` (Step O) | What did the operator change, and what waits for me? | List of waiting items |
| `/workbench` (Step 3) | How do these series line up in time? | Chart stack |
| `/backtest` (Step 6) | Does this rule hold after costs, and after counting every try? | Result sheet |
| `/research` (Step 8) | Which hypotheses wait for me, and where did they fail? | Dossier list |
| `/research/momentum` (MF) | What did the factor do, and how sure can one be? | Factor chart |
| `/research/direction` (Step V) | Do my states occur the way I think, and what did each strategy do in them? | Timeline of the states |
| `/portfolio` (Step 12, may be parked) | What do I hold, and what did it make or lose? | Positions and net value |

The last seven rows follow their specs. The owner can change any question; that costs one line here and saves a rebuild later.

### Kinds of control

This rule decides what stands above the data. It replaces "everything visible" and also "hide the advanced things", which nobody can apply
the same way twice.

| Kind | It changes | Place | Examples |
|---|---|---|---|
| **Question** | What I look at: which coin, which period, which measure, which view | Control bar, always visible | Coin, 7D/30D/90D, US dollars or relative to BTC, anchor date, returns chart or scatter |
| **Method** | How the number is calculated or drawn | Panel "More (n)" | Hedge type, fit window, correlation window, log scale, which strips to draw, the transforms of Step 4's dock |
| **Housekeeping** | Nothing in the picture and nothing in the store | Menu "⋯" at the right end | Export, copy link, list of keys |
| **Action** | Stored data, or it starts work | One labelled button beside the thing it changes, never between view controls | "Edit coins" (add, remove, regroup), "Refresh now" (in the details of the status line), Journal |
| **Safety** | The trading program | Exactly where Step 12C puts it. Never sorted, folded or moved | The two-step kill request on `/portfolio` |

Three kinds of control fall between these rows. For them:

- **A switch between views is always a question.** Chart or scatter; Ratio, Legs or Spread z; Timeline or Event view. It changes what the
  reader looks at. How the same picture is drawn, such as log scale, is a method.
- **A filter with many values is one group in the bar,** with its count: "Chains (6)", "Narratives (12)". A click opens the list. Never a
  wall of buttons.
- **A question that is at its default may fold to a small button, but the button stays in the bar** and says what holds: "as known on:
  live". A click opens the field. Away from the default the button shows the value.

Q-0 writes one kind next to every control in its list, so nobody has to guess on a page.

Three conditions keep this honest in a tool about money:

- **Hidden is fine, silent is not.** A method setting that is not at its default shows as a small labelled chip in the bar, with an x to
  undo it, and the panel has one "Reset" for all of them. Rows that are left out are counted on the same line: "14 coins without a price
  source (show)".
- **The date never hides.** "As known on", the anchor date and the last data time are always visible next to the answer.
- **Nothing is lost.** Every control and number listed in Q-0 stays within two clicks, keeps its keyboard shortcut and its place in the web
  address. Old links open the same view.

### The page frame

```
menu 214 px  | TITLE ROW    Perp                       3 of 6 sources late since 16 Dec  >    [...]    44
             | CONTROL BAR  [BTC|ETH] [3M|6M|1Y|2Y|All] [Basis v]  (marker: high x)         [More 3]   44
Markets      | only where a page needs it: one row of key figures                              at most 72
Coins and    |-----------------------------------------------------------------------------------------
 pairs       | MAIN SURFACE  title with unit and period, fixed readout line, chart
Research     |
Account and  | secondary blocks, separated by space and one thin line, never a box in a box
 system      | texts that a decision or a licence requires, source credits
```

```
QUANT MODE, from 1024 px, without the menu
28 px | Perp | 3 of 6 sources late since 16 Dec > | 18:50 CET | [workspace v] (transforms) | [Quant on] [...]
36 px | [BTC|ETH] [3M|6M|1Y|2Y|All] [Basis v]  (marker: high x)                                      [More 3]
      | MAIN SURFACE, over the full width

PHONE, 375 px
48 px | [menu]  Perp                3 late >
44 px | [BTC|ETH]  [6M v]           [More 5]
      | MAIN SURFACE
```

- **One height each.** The title row and the control bar are 44 px and never wrap from 1024 px on. A text that changes while one looks (a
  status, a count, a clock) can never push the data down. Today it does. The one exception is the band of the status line, for the two worst
  cases. The row of key figures is at most 72 px, and 120 px on `/regime`, where each reading has three lines. On a phone it scrolls
  sideways.
- **The bar** holds at most six groups on one row. What does not fit goes under More, method settings first.
- **Pair Trading** has five rows: title with Screen, Pair, Timeline; the legs, without a box of their own, with "as known on: live" and the
  three buttons; the market bar in one or two lines (approved 19-12-26); the six tabs, in two groups with a gap and a thin line between them
  (Coins, Pairs, Co-movement; then Conditions, Headlines, Coverage; Q-D1); the bar of the open tab. The first tab is still called Screen on
  today's site, and so it is in the tables of this spec. This finishes the approved sketch 4.1, whose second and third row fit in one at
  1440 px. The number of headlines stands in the name of its tab ("Headlines 246"), the number of coins behind the "i". The button
  "Conditions" shows only on Pair and Timeline, where the tabs are not on the screen.
- **Pair Trading on smaller screens.** Below 1200 px the two legs are one button of one line, "Long AVAX / Short HBAR", with the swap button
  beside it. A click opens the choice of both. The three buttons go into "⋯". On the phone Screen, Pair and Timeline are one button in the
  title row, and the market bar is one line that scrolls sideways.
- **Step 4's parts have a fixed place.** The workspace selector stands at the right end of the control bar, the chips of active transforms
  in the bar like every other method chip, and the floating dock stays bottom right. In Quant Mode both stand in Step 4's 28 px line, as
  approved. That line also gets the name of the page and the status in words, because the title row is gone. The market bar of Pair Trading
  stays there too: with rows of 28 and 36 px all eight views start within the budget, so nothing has to be hidden for it.
- **Sizes.** Controls are 32 px high with a mouse (the size Pair Trading already uses) and 28 px in Quant Mode. On a touch screen everything
  one taps outside a chart is 44 px. Signs inside a chart and links in running text keep the approved 24 px (TT-63). No letter below 12 px,
  the smallest size of the site's own scale.
- **Letters.** The serif stays for the owl's wordmark and Home. Tool pages use one title style.
- **Wide screens.** Nothing changes above 1440 px. The content fills the width, as today.

**Texts that must stay visible.** The "indicators, not predictions" line on `/perp` (D-33), the in-sample note on `/pairs`, "Past data only;
not a forecast." wherever Pair Trading shows co-movement, the governance strip on `/research/momentum`, the low-number warning of Step 6,
the licence line on `/equities`, and the source credits that a licence asks for. Each takes one line. A list in the repository names them, a
test looks for them, and none of them may carry the mark that Quant Mode uses to hide prose (`data-qm="hide"`).

### The status line

The status box of today becomes one line at the right end of the title row. It is the same component as Step 4's 28 px line, so there is one
design and not two. "Details" opens everything the box shows today. `<FreshnessStrip />` and `<ChartStatus />` stay on every page;
`freshness-coverage-guard.test.ts` keeps checking that.

The line shows **the worst thing that is true, in words**. The first row that applies wins, and the line ends with the number of other
marked messages ("+2"). All of them, the quiet ones too, stand under Details. The names in brackets are the states of Step R.

| What is going on | What it says, for example | Form |
|---|---|---|
| Two checks in a row got no answer | "Server not reachable since 18:50. Last answer 18:49." | A band of one line under the title row, announced to screen readers |
| The supervisor stopped, or a setting keeps refreshing off | "Refreshing stopped at 09:12." When no time is known: "Refreshing is off." | The same band |
| A source failed and the page has no older value of it either (`unavailable`, one of today's words, which stay beside those of Step R) | "Perp open interest: nothing to show, last try failed at 18:40." | Marked |
| A refresh failed or is overdue, and the last good values are shown (`stale_last_good`) | "Prices: last refresh failed at 18:40." | Marked |
| A source of this page is late or limited | One or two by name: "Optimism late since 24 Nov." More: "3 of 6 sources late, oldest since 16 Dec." | Marked |
| A second source stands in (`fallback_active`) | "Funding comes from the second source since 14:10." | Marked |
| The server is starting | "Starting, data is loading." | Quiet |
| The page is open and no answer has come yet | "Checking the server...", as today, also in the HTML that the server sends | Quiet |
| One check got no answer | "No answer yet, trying again." | Quiet |
| The owner switched a source off (`creator_disabled`) | "Stables: switched off, numbers end 12 Dec." | Quiet, with a pause sign |
| Every source of the page is on and current, and an answer has come | "All data current." | Quiet |

One message stands beside the line, as a chip of its own, and is not counted in the "+2": new data was set aside because its form changed or
it failed a check (`quarantined_broken`), for example "Funding: new form, set aside. Shown until 16 Dec." It is visible whatever the line
says. That is approved for Quant Mode and holds everywhere.

- **After a failed check the page tries again after 5 s.** Only a second failure says "not reachable". Then the waiting time grows, as
  today.
- **On a phone** the line stands in the 48 px bar, in two or three words ("3 late"). A tap opens the full text.
- **It names what is late on this page.** Trouble with data that the page does not use shows on `/system` and not here. Home is the
  exception: its line speaks for the whole site.
- **Names and dates.** Today the API gives one state per group of data, and codes without a date. Phase R1 of Step R stores name, reason and
  last day for each part of the six data sets that can fail in part (`dataset_subsources`); for all others the data set itself is the
  source. Phase R3 brings the states to the API. If it does not pass on name and last day, Q-2 adds them. Until a page has them, its line
  says only what is known: "On-chain: a source is late."
- **When something is being repaired, the text says so at its end**, in Step R's four states: "being repaired", "cause found", "repair waits
  for you", "repaired at 18:10".
- **Words, not codes.** One file turns every reason code into words. A code without words fails a test, and on the page it reads "a problem
  with <source>", with the code under Details.
- The dot at a chart is grey and quiet when all is well. When something is late it says so in words beside the title.

### Menu and phone

- **Four groups** (agreed, Q-D2): *Markets* (Screener, Equities, Regime, Bitcoin Context, On-chain, Perp), *Coins and pairs* (Narrative,
  Pair Trading, Cointegration), *Research* (Workbench, Backtest, Research, Momentum), *Account and system* (Portfolio, System).
  "Cointegration" is the page `/pairs`; its address stays. Today three places are called Pairs or Pair.
- 15 rows of 32 px, four group names of 20 px, gaps, logo and palette switch come to about 730 px and fit a 768 px window. A flat list with
  44 px rows needs about 790 px and scrolls.
- **One list** feeds the menu, the cards on Home and the phone sheet, so a page cannot be missing in one of them. The keys of Step 4 (`g`
  and a letter) do not change.
- **Phone.** One 48 px bar with the name of the page and a menu button; the menu opens as a sheet with the same four groups. "More" opens as
  a sheet from the bottom. The bar of a page keeps two groups. In a wide table the first column stays and the rest scrolls with a visible
  hint, so rows can still be compared; cards only where Step 12 asks for them. A vertical swipe over a chart scrolls the page.

### First screen budget

| Measure | 1440 x 900 | Quant Mode, 1440 | 1024 x 768 | Phone, 375 x 812 |
|---|---|---|---|---|
| Top of the main surface, at the latest | 300 px; Pair Trading 330 | 280 px; Pair Trading 310 | 360 px; Pair Trading 400 | 400 px; Pair Trading 450 |
| How much of it is visible without scrolling | A chart: all of it. A table, list, matrix or timetable: down to its own end or to the lower edge of the screen | same | A chart: at least 300 px, or all of it when it is shorter. The rest as at 1440 | At least 250 px, or all of it when it is shorter |
| Groups in the control bar | 6, and More | same | same | 2, and More |
| Within the start value: today, trial | 0 of 17, 17 of 17 | 4 of 8, 8 of 8 | 1 of 17, 17 of 17 | 0 of 17, 17 of 17 |

- **Where the numbers come from.** The trial of section (a). Four places meet them with 5 px or less to spare: Co-movement (329) and
  Headlines (326) at 1440, `/regime` (356) at 1024, `/pairs/[a]/[b]` (395) on the phone. `/onchain` has more room than its 300 px in that
  table seem to say: they include its line about late data, and the budget is measured without such a line. Then it starts at 239 px. The
  numbers are stricter than the approved 400 px of the Pair Trading spec (UI-59, later 430), which is measured at the box around the chart
  and tested on two views only. In Quant Mode the eight views of Pair Trading were measured; the other pages get that mode with Step 4, and
  Q-0 measures them.
- **How it is measured.** At the top edge of the element marked `data-primary`, on the test data, after the page has settled, with a status
  line that has nothing to report. Today the test server always says that refreshing is off, so the test gives the line a quiet answer. The
  band adds one line of 32 px when it appears; one test shows it and checks that it covers nothing.
- **Every page has a file with its numbers:** `web/e2e/budgets/<page>.json`, and in Pair Trading every view has one. Per width it holds a
  `target` and the last `measured` value, for the top and for the visible part, and once more for Quant Mode at 1440 px. Dusk has no numbers
  of its own: it must measure the same as Paper. A measured value may not get worse: a test fails when a page is more than 4 px worse, and
  CI compares the files with those on `main`. A page is finished when it meets its target, or when its file carries a value the owner
  accepted, with its date.
- **The 4 px count on CI's Linux only.** The monospaced letters come from the computer's own system, so the same line can be a few px higher
  on Windows. There the test reports the difference and does not fail.
- **When the owner has a page taken back,** its old and worse numbers come back with it. The PR writes `taken_back`, with date and reason,
  into the file of that page. Only then does the test accept them, and the page counts as open again.
- **Not a gate, only reported:** the share of the first screen covered by data, the number of Tab stops before the data, the number of
  buttons. The research and variant 1 asked for at least 60 % data on the first screen and 72 % in Quant Mode. With the approved split of
  the Pair page (68/32, in Quant Mode 72/28) the chart covers 57 % and 62 % at most, even if it started at 104 px. The reader can drag it
  wider. Instead of counting Tab stops, a skip link and a key jump straight to the main surface.

### Numbers, dates and words

`web/lib/format.ts` holds one function per kind of value. Every number on a main surface, in a readout and in a table goes through it.

| Kind | Rule | Today |
|---|---|---|
| Language | Always the same English form: 72,300 and 88.6. Never the browser's | "88,6", "US$ 44.962,18" |
| Change in % | With sign. What rounds to zero is "0.0 %", without a sign | "-0.0%" |
| Share or size that is not zero but rounds to it | "<0.01 %" | "0.00%" |
| Funding | % per day: the sum of that day's payments, which is what the site stores. The Hyperliquid snapshot is a rate per hour and says so | "4.000e-4", which is 0.04 % |
| Volatility | % per year, one decimal | "0.4646994 annualized fraction" |
| Money | Unit and K, M, B: "−$31.3M" | "-31327270.399954" |
| Price | Decimals by size, with the unit: $, points, $ per ounce | No unit on the share cards |
| Count | Thousands with a comma, and the right plural | "1 pairs of 2 coins" |
| Missing | The word and the reason. Never 0, never an empty cell | "no value" without a reason |
| Minus | One sign everywhere: − | Two signs in use |
| Dates | "22 Dec" in text and on axes, with the year if it is not this year; "2026-12-22" in tables and exports. No "12/22" | US dates on Narrative |
| Time | A market day is a UTC day and says "UTC". Clock times are Brussels time and say "CET" or "CEST". Pair Trading prints UTC, and its readout adds the device's local time, as approved (UI-60) | Mixed without a label |

Decimals that an approved spec fixes stay, as in Pair Trading; the shared function uses them. Exports keep the raw values. Words on a page
are words a trader uses. Codes, file names, addresses of data providers and Markdown signs stay under Details.

### Colours and shared parts

- **All plots follow Dusk** (agreed, Q-D3), and so do the menu and the sliders. No new colours: `web/lib/chart-theme.ts` reads the site's
  own CSS colours, again after each change of palette or mode, and gives them to both chart libraries. No page writes a colour code.
- **Hue keeps its meaning.** In Pair Trading it belongs to the legs (UI-2). There is no red and green for down and up. A change shows its
  sign, and in dense cards a small neutral bar to the left or right of a middle line.
- **One segmented control and one tab row** for the whole site, with the state in the code (`aria-pressed`, `aria-selected`) and a visible
  difference that is not only colour. A sorted column shows an arrow.
- **Many lines in one chart:** the chosen, touched or filtered lines stand out, the others are faint, names stand at the line ends and keep
  a distance. The app never picks "leaders and laggards" by itself: that would be a verdict on a monitoring page.

**The UI contract.** `web/UI-CONTRACT.md`, at most 6,000 bytes, holds the rules of this section for whoever builds on a page later. It
stands in the folder it is about, as Step C asks, and no document is loaded at every start because of it. Claude, Codex and other agents
read the same file. They find it in two ways: every guard of Q-1 names it in its error message, and every PLAN that touches a page lists it
among the files to read. What a test can check stands in a test and not in this file.

## (c) The phases

Every phase follows the usual way of working: PLAN (only after the owner's go), validation, tests first, check by a second agent, preview
for the owner, merge by PR.

### Step Q beside Step C

| | Step Q (row 11) | Step C (row 12) |
|---|---|---|
| Purpose | Better pages, fewer bugs | Remove what the upgrade left behind |
| May the site behave differently? | Yes: layout, words, formats and repaired bugs. No other change of a number | No. "The site behaves the same" |
| Protected list K1 to K12 | Obeyed. Nothing on it is removed or changed | Obeyed, and written into a guard |
| Old parts that a new one replaces | Stay in the code until Step C. Each gets a row `TQ-n` in the retirement ledger | Removes them with its four proofs and the owner's list |
| `ci.yml` | Adds the checks of Q-1, the browser tests and `next build` | Adds its own checks and the guard on the steps of `ci.yml`, without weakening these |
| Pictures and lists it leaves behind | Reference pictures, route list, snapshot of all answers | Uses them to prove that the cleanup changed nothing |

### Early part, before Step 3 (agreed, Q-D4)

It changes no layout and needs none of the other steps. Like every phase it starts with a PLAN, and that only after the owner's go.

**E-1. Browser tests that run (3 PRs, before Step 3).** Steps 3 and 4 list browser tests among their exit gates (S3-G5, S4-G7, S4-G11), and
some of those files do not run today.

1. Done already, with PR 355: the D-33 browser guard is back in the normal run, `/pair-trading/timeline` stands in `route-inventory.ts`, and
   CI fails when a page is missing from that list.
2. The five other files of F18 join the normal run, or one by one are replaced: for each test the PR names the test that now covers it.
   Three of them need the current test data instead of an older file. `collector-status` gets its own mode, as `daily-data-gap` has.
3. A guard: every `*.spec.ts` in `web/e2e` stands in at least one list that CI runs. The list for the live site does not count. A forgotten
   file fails. A skipped test fails too, unless it stands on a written list with its reason.
4. The five tests that run on Windows only (F28) run everywhere. The store already has a place for a test codec (`DEFAULT_CODEC`). The
   program that makes the test data and the one that starts the server are two programs, so both set it. One step of the first asks for the
   operating system (`pair_trading_seed/supply.py:283`) and must ask for the codec. Tried on Linux this way: all five pass, and so do the
   other 85 tests of their four files. The test codec is temporary and gets a row in the retirement ledger. The laptop step brings a real
   codec that works everywhere (ops spec e4); from then on the tests use that one, with a test key.
5. The flaky tests are understood and repaired, not repeated. The test data is made at one fixed moment, and server and browser start at
   that moment (F30). Proof: three full runs in a row without a failure, at two different times of the day, one of them across a full hour.
6. Browser tests in `ci.yml`, on a production build instead of the development server. One job builds the web app and the islands once,
   makes the test data once, and hands both to about eight parallel parts, which start them and use a stored Chromium. The build knows the
   address of the test API. Making the test data takes 28 s on a machine as large as GitHub's (tried; 17 MB, 3.4 MB when packed), and every
   step of the upgrade adds to it. Handing it on works because all parts start at the same moment (point 5). One list of expected values
   lies outside the data folder (`web/e2e/.pair-trading-manifest.json`) and goes along, and every part unpacks into a folder of the same
   name. Tried: 61 tests pass on data that came this way. All of CI takes at most 15 minutes. An estimate from today's numbers: the 394
   tests take 43 minutes with one worker. After the upgrade it would be about an hour, so eight parts need about 12 minutes with the build.
   If it does not fit, more parts, not fewer tests.
7. One guard names the steps that `ci.yml` must keep. Step C adds its own steps to it.
8. One shared test base for all browser tests. It listens **before** the page opens, sets palette and Quant Mode in advance, and fails on an
   error in the console, an uncaught error, a difference between server and browser output, or an answer of 400 and above. Expected messages
   stand on a short list with a reason.
9. A second kind of click, `humanClick`: the pointer moves in steps and rests 100 ms before it clicks, as a hand does (F27). It is used for
   "Anchor here", for whatever one does with the pointer on a chart, for menus that open under the pointer, and for every control in the
   check "Control without effect" (section (d)). All other clicks stay Playwright's own, which are fast. A slow click costs 0.3 s more
   (measured on 112 tests), so all of them would add about 2 minutes to a run of 43. The deep set (section (e)) has no time limit, so there
   a switch in the test base makes every click slow. That finds a control of this kind that nobody put on a list. `humanClick` turns the
   test of "Anchor here" red, so the repair of that button (QD-18, PT-22) is in the same PR.

**E-2. What shows something wrong today (5 PRs).** Best done before Step 3 too, because Steps 3 and 4 work on the same pages. Each repair
starts with a test that fails. On the PC a merge restarts the API only when a package changed. So the PR says when its repair needs a
restart, and the owner says yes to that one restart. On the laptop the update script does it (ops spec d5).

| PR | Repairs |
|---|---|
| API | The memory that every read of a price file leaves behind (QD-29, with the rules for the new connection); the two undefined names in type notes (QD-24) |
| Status | "Not reachable" only after two failures in a row (QD-6, HOM-02); a refresh never hides a warning (QD-10); `/perp` asks again when the server is busy (QD-30) |
| Numbers | A first `web/lib/format.ts` for the values that are wrong or unreadable now: `/bitcoin-context` in one language (QD-9, BTC-01), funding and volatility on `/perp` (PRP-03, PRP-05), "-0.0%" (SCR-02, EQ-01), "0.00%" for a real unlock (PT-26) |
| Tables and texts | Columns of `/pairs` apart (PRS-01); the sentence that explains "no value" on `/regime` (REG-01) and its stray signs (REG-04); the cut column on `/system` (SYS-01); the drawing error on Screener and Equities (GLB-08, SCR-06, EQ-04) |
| Pair Trading, one commit per repair | The Pair page follows a change of width (QD-8), its links to the evidence tabs go to the tab (PT-20), and its small timetable shows the past too (PT-17). The old answer is marked as old while the new one loads (QD-7, PT-12). Long and Short are off for a coin without a price, with the reason (PT-07). The key of the Timeline draws the Timeline's own signs (PT-24) |

### Q-0. Measure and prepare

- **Freeze.** The commit after Step 11 and 12C is the start. All page probes run again; the new pages get their first numbers. They replace
  the tables above.
- **Inventory** in `web/e2e/capabilities/`, one file per page: every control and every key number, its kind (section (b)), and the way to
  reach it. Made by a script that walks through the pages, then read once by an agent. This is the proof for "nothing is lost".
- **Names.** Every number in a table, a key figure or a readout gets three things in the code, without moving a pixel: its name
  (`data-number`), what it belongs to, so coin or series and date (`data-of`), and its value before rounding (`data-raw`). One small
  component, `Num`, writes them; the Svelte charts do the same for their readouts. Q-0 builds the component and tries it, with the snapshot
  of the screen, on one page. **Every other page gets its names in the first commit of its own PR**, before anything on it moves, and that
  commit takes its "before" snapshot. So no PR touches eighty files at once. The names are not limited to a few chosen numbers: two table
  columns that changed places would then go unseen (planted mistake of Q-G3).
- **Promises.** An agent reads the approved specs of all pages and lists every promise: a sentence that names something a reader can see or
  do. Each one gets a check, or goes on one list for the owner: build it, or strike it from the spec (F17).
- **Test data of real size**, as a second profile beside the present one, so that no existing test changes. 70 coins, 14 of them without a
  price; 3,000 events; 90 days with 250 headlines a day; baskets and attention history; a stored Bitcoin Context; the longest real names;
  one coin with a single day of history; and for each new step the data its own tests use. The layout checks run on this profile.
- **Two snapshots** on the present test data: every answer of the API, with two examples where an address needs a coin, a pair or a number,
  and every number on a page, as soon as that page has its names. The first is the script that Step C's phase C0 needs. It is built here, on
  the seed that Step C names (`seed_e2e_cache.py`) plus the seeds the browser tests load after it, and used twice.
- **For the snapshots the clock stands still**, in the program that makes the test data and in the server, and each snapshot begins with a
  fresh start of both. `time-machine`, a development package, does that (F30). A field that still changes stands on one written list. Tried
  today, that list has three kinds of entries.
- **The snapshot of the screen compares raw values by name, not texts by place.** So a number may move and may be written better, and a
  wrong one is still seen. Folded parts and drawers are opened first. Readouts are taken at three fixed dates. A second test looks at what a
  person sees: the text is what `format.ts` makes of the raw value, and it stands in the row and under the column head that its name says.
- **Seams on paper.** One list compares the code with the final specs where two steps meet: allowed methods in CORS, the list of files that
  may use the language model, the packages in the wheel, the pins of databases, `/system/operator` in the route list with its key and its
  status line.
- **Defect list** in the task folder, one line per defect: number, page and state, what is wrong, kind (section (d)), severity, cause, PR,
  and the test that now catches it. Defects with one cause stand together, so one PR can close them all. It starts with Appendix A and the
  list at the end of section (d).

**Exit:** two runs of the probes and the snapshots on the same commit give the same result. The owner has seen the measured order of pages
and the list of promises that were never built.

### Q-1. Cheap automatic checks

Each tool has to earn its place. In its first run at least one real defect must be found, or a planted one of a kind that today's tests
miss. Otherwise it is not added, and the report says so. The API fuzz has already passed this test (F14).

| Check | Form | Start and target |
|---|---|---|
| Ruff: `F821`, `F811`, `B006`, `B023`, `E9`, `PLE`, `ASYNC110`, `ASYNC240` | Step in `ci.yml` | 0 outside `api/execution/` (80 findings today). A finding in `api/execution/` is counted and goes to the owner. Step C adds `F401` and `F841` later |
| API and web types | pytest, builds the description of the API in the test and compares both sides: names, kinds, and whether a field may be empty | 0 differences. The description is not saved in the repository: with line breaks it is 523 KB, above Step C's limit of 500 KB |
| Every request has a route | pytest: each address the web asks for exists, with a method that CORS allows; no hidden route; every route is on the written list. Walk the routes through FastAPI's own iterator, because nested routers are not seen otherwise | 0. Step C's route guard (C8) is this one |
| API fuzz, reading | pytest with Schemathesis on all GET routes, network closed, a fixed number of examples and a fixed random seed | No server error, no "not a number" or infinity, no traceback, no folder name of the computer in an answer, no difference from the description |
| Refused requests | The description states the text answer that already exists. The six routes without a model and the six with a free form get one that allows extra fields; the two downloads state their file type | Every answer is the same byte for byte before and after, the refused and "unavailable" ones included |
| Craft rules | vitest guard that counts: colour codes outside the colour files (36 today), number functions called directly (142), `toLocaleString` without a fixed language (3), `transition: all` (0), raw reason codes in texts | Each count may only fall. New files start at 0 |
| React hooks: Biome, only `useExhaustiveDependencies` and `useHookAtTopLevel` | Step in `ci.yml`; no formatter, no other rule | A count that may only fall (124 today, all of them missing dependencies). A finding is repaired when a real bug is shown, with its test, because such a repair changes when a page loads data. **New files:** 0 for the order of hooks. For missing dependencies 0 too, or an exception on the line above with its reason (`biome-ignore`), for an effect that is meant to run once. Biome itself refuses an exception without a reason. A guard refuses one for the other rule or for all rules at once, because Biome lets those pass (tried). The outside review reads the reasons |
| `svelte-check` | Step in `ci.yml` | A count that may only fall (129 today without the "implicit any" rule). Islands that Step Q edits get typed props, because a wrong prop is not seen without them |

A second type checker for Python (Astral `ty`, 1,661 messages today) is not used: the checks above find the same kinds of real bugs with far
less to read.

The check that forbids words such as "buy" and "bearish" stays on the routes it covers now. Run on every route it gives false alarms on a
healthy site: the in-sample note on `/api/pairs` says "not a trading signal", and `/perp` and Home have approved exceptions (D-33, D-34).
`/workbench` is covered, because D-40 allows no labels there.

**Exit:** all green on `main`, each check shown failing once on a planted mistake.

### Q-2. Shared parts and the page frame

1. **Shared parts:** `web/UI-CONTRACT.md`; `web/lib/format.ts` for all pages; the segmented control and the tab row;
   `web/lib/chart-theme.ts` takes over the older charts, and the 36 colour codes go. Section (k) asks Step 3's PLAN to make that file,
   because its new library needs it first. If it did not, it is made here.
2. **Frame:** `web/components/shell/PageHeader.tsx`, `ControlBar.tsx` with "More" and the chips, the one-line form of `FreshnessStrip.tsx`,
   the grouped `AppNav.tsx` with the phone sheet, one list of pages for menu, Home and phone.
3. **Same number, same text.** A test compares all places on a page that show the number with the same name.
4. **Trial on three pages:** `/perp` (worst simple page), Pair Trading Screen (most controls) and the Pair page (chart beside a column,
   phone). The owner sees before and after at 1440 and 375 px, in both palettes.
5. **What changes everywhere at once** is the menu, the palette of the plots and the words of the status line. The owner sees it on one
   sheet with all pages. The frame itself moves page by page: `FreshnessStrip` has the old form and the new one until the last page has
   moved.

The checks start at today's numbers, and those may only improve. So work that is still to come does not turn CI red.

**Exit:** the owner approves the three pages. The budget is confirmed, or changed once with a picture.

### Q-3. The pages

Seven PRs, in the order in which the owner sees the pages. Inside a PR each page has two commits of its own: first the names of its numbers,
with nothing moved, then the new page. What two pages share goes into a commit before them. The PR is merged with a merge commit, as the
repository does today, and never squashed. A page's budget and its inventory stand in files of their own. So one page can be taken back
without the others, and without a conflict (tried with `git revert` on three pages of one PR). In the last column stand the audit's numbers.

| Group | PR | Main work | Closes |
|---|---|---|---|
| 1. `/perp`, `/onchain` | Q-2, 3 | Explanations and source lines behind Details, except the required lines. Phone: chart before the chain buttons | PRP, ONC |
| 2. Pair Trading frame and Screen | Q-2 | Five rows above the chart instead of seven. Quiet row buttons. Coins without a price folded into one counted line; "show" puts them back in their own place. Scatter in the place of the chart. Column groups directly above their columns | PT-01 to PT-11 |
| 3. Pairs, Co-movement | 1 | Table rows of one line; a reason once per row. Names on both sides of the matrix, cells of at least 13 px, a real colour key. All coins stay; a filter by narrative and a switch for coins without a price make the cells larger | PT-12, PT-13 |
| 4. Conditions, Headlines, Coverage | 1 | Strips with lowest, middle and highest value; the drawing of spec 7.4 stays. Items of at most two lines and a search field. A phrase that holds for a whole column stands once, in its head | PT-14 to PT-16 |
| 5. Pair page | Q-2 | Width switch in the bar. Leg evidence and timetable below both columns, at full width. Readable strips and bins under Spread z | PT-18, PT-19, PT-21, PT-22 |
| 6. Timeline | 2 | One bar instead of ten rows; the rest under More. The key shows only the signs in view. Lanes without events in view fold into one counted line. **All 77 frozen functions stay** | PT-23, PT-25 to PT-27 |
| 7. `/screener`, `/equities` | 3 | Price with unit and time on each card; "Edit coins"; "Arrange by", which says what it did and when; key for line, marker and dot | SCR, EQ |
| 8. `/regime`; `/pairs` with `/pairs/[a]/[b]` | 4 | Readings in a row with separators; charts of at least 150 px. Pairs: search, sort, a row is a link, one line that says how it differs from Pair Trading | REG, PRS |
| 9. Home; `/system` with `/system/operator` | 5 | Small owl row, instrument on the first screen (Step V builds the instrument itself, with its own budget; this row keeps the owl row and the headings). System: problems first, healthy rows folded with their count, filter "only problems" | HOM, SYS |
| 10. `/narrative`; `/bitcoin-context` | 6 | Tabs that show which one is open, names at the line ends, the cause of the slow Discovery tab. One part "How this is built" instead of the same remarks four times | NAR, BTC |
| 11. `/workbench`; `/backtest` with `/research`; `/research/momentum`; `/research/direction` (Step V); `/portfolio` | 7 | Frame, wording and flaws. Their layout was specified a short time before, so change only what the measures or the owner point at. `/portfolio` only if it is built | - |

**What stands above the data, page by page.** The frame alone is not enough on most pages. This table says what makes the room, so nobody
has to look for it in five rounds. The numbers of the trial in section (a) were measured this way. (At 1024 px Screen, Pairs and the Pair
page still had a bar of two rows there; with the method settings under More it is one row.) What is not in the bar stands under More or
Details, and nothing is lost.

| Page | From 1200 px | 1024 px, where it differs | Phone |
|---|---|---|---|
| Pair Trading, every view | The legs without a box of their own | Both legs in one button | Both legs in one button; the market bar in one line that scrolls sideways |
| Screen | Returns or co-movement, chart or scatter; bar size; anchor; dollars or relative to BTC; More | - | Anchor, bar size, More |
| Pairs | Bar size, window, More with hedge and fit. Which set, and how the numbers are made, behind the "i" | - | - |
| Co-movement | Bar size, window with the date it ends on, "Show", More with the order. Above the matrix stands only the line on how to read the colours. The number of coins and "Past data only; not a forecast." stand in one line under it, the rest behind the "i" | - | Bar size, window with its date, More |
| Conditions, Coverage | Only the frame | - | - |
| Headlines | The fold-out heading "Headlines and announcements" goes, because the tab says it. One bar: all coins or my two legs, search, "Hide round-ups", More with "Refresh every", time of the last update | Search opens from a button | The first switch, search button, More |
| Pair page | Ratio, Legs or Spread z; bar size; anchor; More with amount and split | - | The same without the anchor; its date stands in the title of the chart |
| Timeline | Coins, period, step buttons with Reset, anchor, Event view, More. The key is one line of the signs in view, and "All signs" opens the rest | The same without the anchor; its date stands in the chart. Five signs in the key | Period, step buttons, More. Two signs in the key |
| `/perp` | Coin, period, measure, More with three of the four select boxes | - | Coin, period, More |
| `/onchain` | Measure, period, "Index = 100", "Chains (6)", More. The key of the chart is one line with sign and name. Subtitle and sources behind Details | - | Measure, period, More. The key scrolls sideways |
| `/regime` | Weight, source and dates of each panel behind its status dot. A source that failed is named in the status line | - | The readings scroll sideways in one row |
| `/system` | The summary is one line: supervisor, last sign of life, next refresh, repaired today; Details; "Only problems" | - | Two buttons |
| Home | Owl and name in one row of 64 px. The status line speaks for the whole site | - | The same |
| `/screener`, `/equities` | One bar; the notes in one line | - | Two groups and More |
| `/pairs`, `/pairs/[a]/[b]` | Only the frame | - | Only the frame |

**Approved places that would change.** Nothing on this list loses a function. Two of them are agreed since 23-12-26, with the answers to
section (m). The outside review of r3 recommends the whole list. Even so the owner sees each of the others with a picture, at the preview of
its group, and decides there. The specs of Pair Trading, the Timeline, Step 4, Step R and the momentum factor were checked for this list.
Reading the other page specs in Q-0 may add lines.

| Approved place | Would become | Why |
|---|---|---|
| Timeline spec 3.10: the control deck holds all settings | Scope, period, step buttons with Reset, anchor and Event view stay in the bar. L1, L1b, windows, hedge, fit, span, alignment, orientation and layers under More; Export in "⋯" | Ten rows of settings leave 40 px of the Timeline visible |
| Pair Trading 4.1: three shell rows; both legs always open | Two rows from 1200 px wide. Below that one button for both legs, "Long AVAX / Short HBAR", with the swap button beside it | The third row holds only counts and three buttons. On the phone the legs alone are 117 px high |
| UI-47, your choice of 19-12-26: the figures of the market bar wrap to the next line | The same from 1024 px. On the phone one line that scrolls sideways | On the phone the five figures are 151 px high, a third of what the budget allows for everything above the data |
| QU-3: the first tab is called "Screen" | "Coins". Only the label; the address stays. **Agreed** (Q-D1) | The view above it has the same name |
| 7.1: scatter as a panel of its own | In the place of the chart, chosen with the same switch | It pushes the table down to 1,400 px |
| UI-63: registry, one line per venue, on the Screen tab | The same lines on Coverage, with a link | It says how a coin was matched, not how it moved |
| UI-47 and 7.1: market bar on every tab, with a button that opens Conditions | Not on Conditions. The button only on Pair and Timeline | That tab shows the same numbers, larger. Where the tabs are on the screen, Conditions is one of them |
| 7.1: every coin has a row in the order of the list | Coins without a price stand in one counted line. "Show" puts them back in their own place | 14 rows without a number between the others. The order itself does not change (AC-MF-10 of the momentum spec) |
| UI-64: the parts of the coin drawer are closed when it opens | Still closed, with the key figure of each part in its heading (PT-11) | A row of closed headings says nothing |
| UI-58: no tab above 6,000 px, tested with 22 coins | The same limit, tested with 70 coins and a real day of headlines | The rule is green in the test and broken on the site |
| S34-Q4: Workbench is one entry in the menu, after System | In the group Research. **Agreed** (Q-D2) | It belongs to Backtest and Research |
| UI-46: the shell counts the headlines in a line of its own, with a link | The count stands in the name of the tab: "Headlines 246". On Pair, where the tabs are not on the screen, the line stays | One row less above the chart |
| 7.7: leg evidence and small timetable under the chart, in the left column | Below both columns, at full width | 1,500 px of empty space on the right |
| 7.7: one strip of 48 px for all series under Spread z | 48 px for each series | Lines of 12 to 18 px high show nothing |
| Small timetable: today to 90 days ahead (repaired in E-2, shown in that PR) | 45 days back and 45 ahead, as on the Timeline page. Later events counted, with a link | The past is a strip of 3 px |
| Timeline spec 3.2, rule 4: "Every empty stretch has a phrase" | Lanes without an event in view fold into one line that counts them, names them, gives the phrase and opens them | Empty lanes push the full ones off the screen |
| Step 4 (a)3: Quant Mode's 28 px line holds clock, health dot, count, selector and chips | It also holds the page's name, and the status in words | The title row is gone in that mode, and a dot does not say what is wrong |
| 7.9: 20 headlines, then "Show 20 more" | The same, with headlines about coins that are not in the list behind a count | Many of them are about coins one cannot choose |

**How one page is done**

1. Write down its question, its main surface and its states (section (d)) before touching code.
2. Before picture and measures.
3. Rounds with **one target each**. Change one thing, measure again, note target, change and numbers in a short log. Never go back to a
   target that was closed. At most five rounds; stop after two rounds without gain. AI agents tend to add and rarely remove, so the log also
   gives the number of visible controls and the lines of CSS before and after. The first may not rise. The second needs a reason when it
   does.
4. Look at the picture small and in grey. The largest and darkest block must be the main surface.
5. Both snapshots are compared. Every value that changed is on the list of corrections, with its reason.
6. Owner preview: before and after at 1440 and 375 px, both palettes, at most five lines of text per page. The previews come in six sets:
   the three pages of Q-2; PR 1; PR 2; PR 3; PRs 4 to 6; PR 7.

**When a page misses its target** after five rounds, the work stops. The owner sees the picture and what would have to go. Either something
goes, or the owner accepts the value, and it stands in the page's budget file with the date. Nobody hides something needed to make a number
fit.

**Exit per group:** budget reached or accepted, detectors at 0, inventory complete, snapshots explained, the owner's yes at the preview.

### Q-4. Deep checks

Section (e) holds the content, in five PRs: the stories; the followed numbers; states, late answers and time; parallel use, memory and old
files; test strength. The part on `api/execution/` may run at any time after Step 11.

### Q-5. Close

1. All S1 and S2 defects are fixed, and the eleven rows with a star in Appendix A whatever their severity. Any other S3 or S4 is fixed, or
   the owner accepts it by name, with a reason.
2. **One read-only run on the live site** with the existing live configuration (`web/playwright.live.config.ts`), extended to all pages. It
   blocks every request that is not a GET. It checks what test data cannot show: overlaps, page heights, console errors, warnings without a
   named cause, the same number in two places, and three of the followed numbers. It clicks nothing on the list of controls that are never
   clicked (section (e)). One run, one round of fixes, one more run. Each run on the laptop, this one and the one of section (e), is one
   prepared command. The owner starts it, or an agent with access does so after the owner's yes.
3. **Outside review** (Q-D5) of the whole difference since Q-0.
4. Up to 20 reference pictures, made by CI on Linux, at most 150 KB each. They show Step C that nothing moved. CI may not commit; an agent
   takes them from the run and adds them in a PR.
5. Final report: gates with their output, before and after table, defects by kind, which tools were dropped, what the owner accepted.
   Handover to Step C.

### What goes first if the step gets too big

In this order: the hook count; the reference pictures; group 11 beyond the frame; test strength outside `api/execution/`. Never cut: the
browser tests that run, the two snapshots, the test data of real size, the budget, the three stories, the followed numbers.

## (d) From a flaw seen by eye to a check that finds it

The owner found most flaws by looking, after the tests had passed: 19 and 20-12-26 on Pair Trading, and 91 in the audit of 22-12-26. The
tests asked whether something was there, not whether it could be read. So each kind of flaw becomes a check that runs on **all** pages.

| Kind of flaw | Example from the site | Check | State |
|---|---|---|---|
| Text over text, a line through text, cut text, broken words | "MOVEMEN T"; "0" over "Oct '25" | `flaws()` in `pair-trading-layout.spec.ts` | Exists for Pair Trading; extend to all |
| Two values read as one | "0.000330.040" on `/pairs` | Space between two neighbouring cells of at least 8 px | New |
| Raw codes instead of words | `insufficient_overlap`; "feeds:rate limited"; `` `Total` `` | Pattern search on visible text; every reason code has words | Exists for Pair Trading; extend. Source names have an exception |
| Number in the wrong form | "841,644277"; "4.000e-4"; "-0.0%"; "0.00%" for something | Pattern search on visible text, with the browser set to nl-BE and Brussels, and again to en-US and UTC. Both give the same text, apart from the device's local time that Pair Trading adds (UI-60) | New |
| Runs off the screen | Pair page after a turn of the phone | Every page at 320, 375, 768, 1024, 1200, 1440, 1920 and 2560 px, **reached by resizing, not by reloading** | New |
| Invisible in Dusk | Reference line, small charts, calendar icon | Contrast of at least 3 to 1 for lines and icons that carry data, marked `data-mark`. Grid lines, and lines that are faint because another one is chosen, are left out | Exists for one line on two pages; extend |
| Axis without numbers or unit | Strips under Spread z, dot strips on Conditions | A chart has at least three labels per axis and names its unit; a strip or a small chart has its lowest and highest value | New |
| Key that does not match the chart | The Timeline's signs (F9) | Key and chart use the same symbol by its id | New |
| Stretched drawing | Scatter with ovals | Circles stay round | New |
| Same number, two roundings | End values of the legs | `data-number` comparison | New |
| Wrong order | Headlines with the oldest first | Dated lists state their order; the test checks the dates | New |
| Impossible count | 45,778 of 44,639 stored | API test: a part is never larger than its whole | New |
| Wrong plural | "1 pairs of 2 coins" | One helper for plurals, and a search for "1 ...s" | New |
| Table cut without a hint | The column "Retr" on `/system` | A box that scrolls sideways shows that it does | New |
| Box in a box | Four views (F1) | Between the page and its main surface there is at most one drawn border | New |
| Unclear which button is on | Tabs on Narrative | State in the code and a visible difference that is not only colour | New |
| Control without effect | Quant mode on a phone; "Anchor here" (F27) | Each question and method control in the inventory changes the picture, the address or a request, when it is clicked as a hand does it (`humanClick`, E-1). A choice that is already on is left out | New |
| Empty while data exists | Event list with zero rows at 375 px | On the test data every list shows at least one row | New |
| Old answer under new settings | Pairs tab (F7) | Answer delayed by 5 s: within 300 ms the old answer is marked as old, in words and in the code (`aria-busy`) | New |
| Warning that is always on | "Upstream provider degraded" (F3) | The text names source and date; the live run fails on a warning that has no row in the defect list | New |
| Promised, never built | Names on the matrix (F17) | The list of promises of Q-0 | New |
| Reads like a failure but is not | "0 of 61 coins" for market-wide sources; "no value" on `/regime` | None. Looking and thinking | By eye |

**States.** Every main surface is checked in twelve states: full; loading for more than 1 s; server just started; empty; one source failed;
API not reachable; old data; no value for the newest day; settings changed and the answer not yet there; one single item; the most items
with the longest names; and a method setting that is not the default. The answers for these states are built from the API's own answer
models, so an impossible answer cannot be tested by accident. In each state the page says what is missing. A gap is never drawn as 0, and an
older value is never shown as today's. Four states run on every PR (full, empty, one source failed, old answer), all twelve in the deep set
(section (e)).

**What stays for the eye.** Whether the question is the right one, whether a word is understood, whether a page feels calm. For this there
are the owner previews and the outside review, not a score (F25).

**Severity.** S1: a wrong number, a number that can be read as another one, or a possible loss of money or data. S2: something does not
work. S3: hard to read or to use. S4: cosmetic.

**How a bug is fixed, in every phase:** find the cause and write it down; write the test that fails; make the smallest repair; keep the
test. If the cause is in a step's spec, that spec is corrected in the same piece of work. A repair and a new idea never share a PR. After
two failed attempts it goes to the owner with what is known.

**First entries of the defect list**, next to the 91 of Appendix A:

| # | Severity | Defect | Where |
|---|---|---|---|
| QD-1 | S2 | `/timeline/study` answers 500 for an unknown narrative (F14) | Repaired (PR 355) |
| QD-2 | S2 | Every request writes a traceback to the log (F15). The repair has its own test: a request with a made-up secret in its address gives one clean line without the secret | Repaired (PR 355) |
| QD-3 | S2 | The D-33 browser guard is in no run list, and fails (F18) | Repaired (PR 355) |
| QD-4 | S2 | Five more test files in no run list (F18) | E-1 |
| QD-5 | S3 | Flaky browser tests (F19) | E-1 |
| QD-6 | S2 | One lost or slow answer shows "API server unreachable" for two minutes (F4) | E-2 |
| QD-7 | S1 | Pairs tab: numbers of the old settings under the new ones, without a sign (F7) | E-2 |
| QD-8 | S2 | Pair page off the screen after a change of width (F8) | E-2 |
| QD-9 | S1 | `/bitcoin-context` in the language of the browser (F5) | E-2 |
| QD-10 | S3 | "Upstream provider degraded" without saying what; hidden while a refresh runs (F3) | E-2 (hidden), Q-2 (words) |
| QD-11 | S3 | Overlapping text on `/onchain`, `/screener`, Home (F12) | Q-3 |
| QD-12 | S3 | Accessibility: control inside a control on `/onchain`; five controls there whose name differs from their text; 14 small targets on `/pairs` | Q-3 |
| QD-13 | S3 | Refused requests differ from the description; routes without a model (F16) | Q-1 |
| QD-14 | S3 | Phone: the menu hides the current page; the Quant mode button stands there although the mode starts at 1024 px; `/narrative` and Co-movement too wide at 320 px (F10) | Q-2, Q-3 |
| QD-15 | S3 | Live, Headlines and Coverage are higher than the approved 6,000 px (UI-58) | Q-3.4 |
| QD-16 | S3 | Three approved things never built (F17) | Q-3 |
| QD-17 | S4 | "collector:collector stopped"; the name of a program setting in the status text | Q-2 |
| QD-18 | S2 | "Anchor here" does nothing with a real mouse, and its test does not notice (F27) | E-1 |
| QD-19 | S2 | Five browser tests run on Windows only, so CI never runs them (F28) | E-1 |
| QD-20 | S1 | The store for CoinGecko values works on Windows only. After the move to Linux nothing new would be stored and the history could not be read (F28) | Spec closed on 23-12-26 (ops e4). Built with the laptop step, before the move. Not Step Q |
| QD-21 | S2 | The simulated results of Step 10 could not reach `/portfolio`, because no message for them was defined (F29) | Spec closed on 23-12-26 (Step 12 (j)). Built with 12C, followed in story 2 |
| QD-22 | S3 | Test data and test server follow the real clock, so two runs do not give the same answers (F30) | E-1 |
| QD-23 | S2 | No spec said how the order program sees that a report without a dossier clears its gate (F31) | Spec closed on 23-12-26 (Steps 9 and 11). Built with Step 9, followed in story 2 |
| QD-24 | S4 | Two undefined names in type notes (F21). Python never runs them, so nothing breaks today | E-2 |
| QD-25 | S4 | Each request of Pair Trading keeps its time limit of 30 s after the answer has come (F23). Harmless, but it looks like a leak. The one place that sets the limit should also clear it | Q-2 |
| QD-26 | S1 | Step 10 was written for settings that the exchange library does not have, and its test "shadow mode never sends an order" watched a way that orders do not take. And the library shows the trading key as soon as its settings are turned into text, while the filter for the logs sees none of the library's lines (F32) | Settings and orders: spec closed on 23-12-26 (Steps 10 and 11). The key: closed in the specs too (Step 10 (b) and E6, Step 11 a2, b2 and L6). Built with Step 10, followed in story 2 |
| QD-27 | S1 | The cost of an order under one name with two formulas, one of them without the side of the order (F33) | Spec closed on 23-12-26 (Steps 11 and 12). Built with Step 11 and 12C, followed in story 2 |
| QD-28 | S2 | The order program did not know the six words of Step R for the state of a source. A healthy source would have counted as "not reachable", and nothing could be traded (F35) | Spec closed on 23-12-26 (Steps 9 and R). Built with Step 9, followed in story 3 |
| QD-29 | S3 | The server keeps 0.5 to 3 KB at every read of a price file, because the database connection of a thread is never renewed (F34). A new connection after 200 reads stops it (tried). Rules for it: `_connect()` in `api/data/cache.py` counts the reads of its thread. It changes the connection only at the start of a read, closes the old one by hand, and opens the new one through the same function, so with the same settings. Every caller fetches its whole table in one go, so nothing is open at that moment; a guard test keeps it that way. Tried with a change after every third use: 16 threads beside a program that keeps replacing files read 960 tables, none wrong and no error, and all 19 views in three tabs behave as before. A new connection takes 8 ms. The PR runs the test with three tabs (section (e)) as well | E-2 |
| QD-30 | S2 | `/perp` stays empty, or without its older history or its models, when the server answers "busy" (F36). The page asks again after 1, 2 and 4 s (tried), and says so while it waits. After that it shows a "Retry" button, as Pair Trading does | E-2 |
| QD-31 | S1 | The exchange library ends the whole order program when its output cannot be written, and a simple filter on the output would make that more likely (F37). Open orders would then stay at the exchange with nobody watching them | Spec closed on 23-12-26 (Step 10 (b) and E6, Step 11 a2). Built with Step 10, tested in its gate E6 |

## (e) Verification: what the steps test, and what Step Q adds

Each step of the upgrade brings its own tests. Step Q does not repeat them. It tests what lies between the steps, and how strong the
existing tests are.

| Subject | Already tested by | Step Q adds |
|---|---|---|
| No look into the future | Step 1 canary; Step 2 transforms; Step 6 | Test strength of those modules |
| Readout under the cursor | Step 3 (S3-G3, 500 cases) | The same number in the table, the readout and the export |
| Costs, fills, funding in a backtest | Step 5 | Three trades followed by hand |
| Counting of tries, DSR, PBO, CPCV | Step 6 | One stored campaign calculated again with separate code |
| Kill switches, crash of the order ledger | Steps 9 to 11 | Test strength, and story 3. **No edit in `api/execution/`** |
| Profit and net value of the account | Step 12 (PF-G2) | One closed trade followed |
| Kill request on `/portfolio` | Steps 9 and 12 (PF-G9) | It is visible at all three widths without opening a panel. No test presses it on the live site |
| Self-repair of feeds | Step R | What a page shows while a repair runs, and what a bad delivery does on its way to the lake, the page and the order program (story 3) |
| Workspaces with a missing series | Step 4 (S4-G9), Step 3 (S3-G2) | Old workspaces after the change of the frame |

### Three made-up stories through all steps

Each step tests itself. Nobody tests the way from one step to the next. Reading the specs side by side, and trying a few things, was enough
to find six places where it broke (F28, F29, F31 to F33, F35). So three stories with made-up data and known values go from step to step, on
a scratch copy and with the network closed.

**One test per hand-over.** The real code of the giving step writes, the real code of the receiving step reads, and the test compares both
with the expected value: the value itself, its unit, the day it belongs to, the moment it was known, and the name of the series. What one
test produces is what the next one starts from, so a mistake travels on and shows at the end. The expected values are calculated by hand
once and stand in a small file.

Stories 1 and 2 are two, because the steps are not one chain. The site's own list of coins, the list of coins on Hyperliquid and the two
coins that may be traded are three different lists, and a new coin never reaches the order program. Story 3 follows a delivery that is
wrong.

**Story 1: a new coin joins.** Twelve coins that do not exist, with 400 days of prices and funding, inside a made-up ranking of 150 coins.
One of them joins on a known day. It has one gap, one price that is corrected afterwards, and one unlock whose date is moved. The clock is
made up (`time-machine`).

| Hand-over | What must be right | What the test has to respect |
|---|---|---|
| A provider's ranking, to the site's own list of coins (Step O) | The day it joins. Before that day no page that uses this list shows it | A ranking counts only when it reaches place 120 with at most five places missing. **A coin does not join on the day it enters the top 100.** It joins when at least 11 of its last 14 daily rankings have it at place 105 or better, none of them beyond 120, over at least 12 days. So the made-up coin starts at places 118, 112 and 107, stands at 95 from its fourth day on, belongs to no class that is left out, and joins on its 14th day, inside the top 100 (asked of the site's own code). A day of joining exists only in the mode "enforce". That word stands in a file of the owner that no program writes (O-INV-3); in real life the owner merges the PR that changes it. The test brings its own copy of the file |
| The list, to the collectors and stores of Pair Trading and Narrative, to its row on the page and its unlock on the Timeline | Price, change since the anchor date, day and size of the unlock. Narrative data from its time as a candidate is there on its first day. "As known on" a day before the unlock was moved shows the old date; prices show their present value there, as approved | In real life a person approves the coin's market identity and its unlock file. The test writes both in their approved form |
| The files of Hyperliquid's own list, to the lake (MF, 1), to its rank among the twelve (MF) | Rank on one day, counted by hand. No rank before its 60th day there | Fewer than ten coins give no rank at all |
| The owner's watchlist, to the lake, to the catalog and its transforms (2), to the readout in `/workbench` (3) | Value, unit and day under the cursor. The gap stays a gap. Asked as of a moment between the two deliveries, the old price; asked as of today, the corrected one | The lake is filled twice: first with the old price, then, with a later "known since", with the corrected one. In a single run the test would prove nothing. The question uses the lake's normal way of reading (`observed`). This part of the lake takes its coins from the watchlist, the benchmarks and the pairs, not from the site's list |
| End: a backtest of this coin alone (5), and a set of rules with this coin for the order program (9) | Both refuse and say why. The backtest says `impact-spread-gap`; the rules are refused with the name of the coin and the reason | The rule of the test holds the coin from the first day, because the backtest asks for these data only while a position is open. Price impact, and the funding of three exchanges, are stored for BTC and ETH only, and only these two may be traded (D-42) |

**Story 2: BTC with a made-up past** of four years that ends with the last full UTC day before the test runs. The expected values hang on
day numbers and not on dates.

| | Hand-over | What must be right | What the test has to respect |
|---|---|---|---|
| 1 | Raw files, to the lake (1), to catalog and transforms (2), to `/workbench` (3) | First and last day, number of rows, three values | The normal way into the lake takes at most 5,000 candles, about 208 days of hourly prices. This test uses 200 days |
| 2 | Lake, to a backtest (5), to the campaign report (6) | Three trades calculated by hand: price, impact, fee, funding. The number of tries. The report clears | The report needs the four years. They are written with the lake's own function, as Step 6 does in its positive test (H1b), with the pattern that is planted there |
| 3 | A rule in the language of Step 7 on the same data, through its three zones, to a dossier with the owner's decisions (7, 8), to the exported file (11), to a set of trading rules signed with a test key (9) | The fingerprint of the rule, the numbers of report and dossier and the hash of the file are the same at every station. One changed letter in the file, and the order program refuses it | A campaign from `/backtest` never becomes a dossier, so this rule takes its own way from the start. The plan of the zones, the unlock of zone 3 (one retypes twelve characters) and the signing (a hidden password) work at a terminal only. The test uses these programs unchanged, through a made-up terminal (`pty` of Python) |
| 4 | The report of the backtest above, without a dossier, to its own exported file (9), to signed trading rules (9) | The same checks. After one more try in the same campaign the old report gives no file any more, until a new report counts that try too | A campaign can grow by tries without a new report. The old one would still say "clears", with a figure calculated for too few tries (F31) |
| 5 | Home's reading of the day, confirmed on Home, through the site's feed for the order program (11), to the order program (9) | The same reading and day, the hash of the feed, and the position size that follows from it | The real API serves the feed; no part of the test stands in for it. The order program asks for it only at an address of the private network, so this part runs in a closed network of its own with one address from that range (below). It wants 61 full days and 49 full hours of prices, a fresh sign of life from the supervisor, and sources that are not late. **The moment of decision is worked out last,** when the API, the stand-in and the order program all run and answer: the next full minute that is at least 20 s away, because the rules hold hours and minutes (`00:05`). Only then are the rules signed with it and approved, and the program armed. (It starts with the same rules under another moment, because it takes account and coins from them.) If the program is armed too late for that minute, the test does it once more with new rules. After that it fails and names both times |
| 6 | The order program in testnet mode, to a stand-in for Hyperliquid on the same machine (10), to the site's archive of the account (12A) | Price, size and fee of each fill, and the number of its order. One order is filled only in part | The test builds the program's exchange part through the two address arguments that Step 10 keeps for tests, with a certificate made for this run (F32, tried). The archive takes its web client from outside, so its own check of the address stays as it is. The library shows the key when its settings are turned into text (F32). So the key is made for this run and is also the bait: the test's own start program prints one of those settings and later stops the hard way, and then the test searches the whole folder of the run, with all logs, stores and messages, for the key. It may be nowhere |
| 7 | The order program's signed note (12C), to `/portfolio`, joined by the number of the order | Position, and profit after fees and funding, shown as testnet and never added to the real account | The site refuses a note that is more than 300 s off. On the real clock that is no obstacle; the refusal itself is tested by Step 12 (PF-G9) |
| 8 | The order program in shadow mode, with prices from the stand-in (10), its simulated fills and funding as signed messages (12C), to `/portfolio` | Price, size, fee and funding of each simulated fill, joined by the order program's own number of the order. Shown as shadow, and no real or testnet figure changes. The stand-in got no signed action | This mode starts only with a passed report of the testnet phase, has a data folder of its own, and refuses to start when a variable with a key is set. The test writes that report in its approved form (F29). Funding falls due at the full hour: the test calls the program's own function for it with the next full hour while the program is stopped, and the program's own sender sends it |
| 9 | The cost report of Step 11 and `/portfolio` (12C), for the same closed orders | Delay, price impact, fees and funding agree to the millionth of a dollar. The part that was not filled has two prices and two names (F33); each place shows its own, with its name | The report reads a copy of the order program's ledger that is made at night. The test makes copy and report at once, with the programs' own functions |

- **Two clocks.** Hand-overs 1 to 4 stand on a made-up clock. Hand-overs 5 to 9 need several programs at the same time and run on the real
  one: the stand-in gives every message the present time, because the order program throws away prices that are older than 60 s. No tool
  changes the time of a running program.
- **No new hour in the middle.** The part on the real clock may take ten minutes. When it would begin in the last ten minutes of an hour, it
  waits until five seconds after the full hour, and its log says so with the time at which it goes on. It never skips and never fails for
  that reason, and the wait does not count in the ten minutes.
- **A closed network of its own.** Hand-overs 5 to 9 run inside a small network that the test makes for itself (`unshare`, a standard tool
  of Linux). In it is one address from the private range, which the order program insists on, and no way out. So nothing can leave the
  machine, nothing meets the private network of the computer it runs on, and after a crash nothing stays behind: the network ends with the
  last program in it. Tried with the real exchange library and with a browser, and after a hard stop.
- **The right it needs.** To make such a network a program needs one right of an administrator (`CAP_NET_ADMIN`), but only inside that
  network. In our cloud container every user has it (tried). Ubuntu 24.04, on which GitHub's machines run, keeps it from normal users, so
  there the job opens the network with `sudo` (allowed there, not tried by us). Where neither works the test fails and names the missing
  right. It does not skip. This part never runs on the owner's computers.
- **What the stand-in learns.** Step 10's `fake_hl_venue.py` plays back recorded answers. Q-4 teaches it four things: to fill an order,
  whole or in part, on its stream, because that is where the library sends it; to stream book, best prices, trades, and mark price with
  oracle price and funding, each at least once a minute, because a silent stream counts as a failure; to answer the nine questions of the
  account archive; and to do this under the testnet name and, for shadow mode, the mainnet name.
- **Hand-overs 6 and 7 run twice.** The second time the order program is stopped in the middle and started again. It comes back switched
  off, as Step 9 asks, the test arms it again, and the end values are the same.
- **A job of its own,** because hand-overs 5 to 9 need the packages of the order program (`--group execution`) and the right above.
- **If Step 12 is parked,** story 2 ends with hand-over 6, in the order program's own ledger.

**Story 3: a bad delivery.** BTC once more, in one program on a made-up clock and with Step 9's own test gateway, so without the exchange
library. A source that the order program needs delivers a price that is a thousand times too high. In a second round the file has a new
form.

| Hand-over | What must be right | What the test has to respect |
|---|---|---|
| The delivery, to Step R's check, to the lake (1) | The delivery is refused and stands in the list of refused ones. The lake has the same rows as before, and gives the same answer as before | A real fall of 45 % in the same test passes, as Step R asks. So it is the check that works, and not a rule that refuses everything |
| The state of the source, to the page (R3, Q-2) | The message "set aside" with the day of the last good value, in the normal view and in Quant Mode. The chart ends on that day. A saved workspace with this series still opens and says what is missing | No other message may cover this one (section (b)) |
| The state of the source, through the site's feed (11), to the order program (9) | A new position is blocked, closing one is allowed. After more than 300 s the program closes everything and locks itself | All six states of Step R's table go through the real reading function, beside today's words, and the worse of the two counts (F35). A word that neither step knows counts as "not reachable" |
| A good delivery afterwards | The message goes, the chart has its new day, the source is fresh. The order program stays locked until the owner signs the reset | The test signs with a test key |

### Follow a number

A bug between two steps gives a page that looks right with a number that is wrong. For fourteen numbers a test starts at the stored raw
rows, calculates the value with separate, simple Python that imports nothing from the code under test, and compares it with the API's answer
and with the text on the page.

| # | Number | Typical trap |
|---|---|---|
| 1 | Change since the anchor date, Pair Trading Screen | Bar that opens or closes at the anchor; dollar or tether |
| 2 | Funding of one day on `/perp` | A day with a missing payment shown as complete; payments per hour and per 8 hours mixed |
| 3 | Total open interest | Coins or dollars; an exchange missing |
| 4 | Net liquidity on `/regime` | Millions or billions; weekly series between two dates |
| 5 | Active addresses on `/onchain` | An unfinished day counted as a whole one |
| 6 | Total narrative score | Weights not rescaled when a source is missing |
| 7 | Pair ratio and its z-value | Window with or without the last bar |
| 8 | A readout in `/workbench` | The cursor's date shown instead of the date the value belongs to |
| 9 | Deflated Sharpe Ratio of one campaign | Failed and cancelled tries left out of the count |
| 10 | Momentum rank of one coin | Today's list of coins used instead of that day's |
| 11 | Result of one closed trade | Fees, funding, a position that crosses zero |
| 12 | "Oldest since" in the status line | Brussels time taken for UTC |
| 13 | The instrument on Home | A reading that ran out still counted |
| 14 | The change chips on `/screener` | Compared with the last closed bar or with the running one |

For each number the typical mistake is made once on purpose, to see the test fail.

### Time

The clocks of the server and the browser are set to a list of difficult moments (the way of F30), and the followed numbers and the date
texts of all pages are checked at each: the change to summer time on 28-03-2027 and back on 31-10-2027, a 29 February, the first of a month,
and the hour after midnight in Brussels, when UTC is still a day behind. One test leaves a page open over midnight and over a night of
sleep: afterwards it shows the new day and one refresh, not a hundred.

### Browser

- **Late answers.** On each page: choose A, then B, and let the answer for A come last. The page must show B. The same for leaving the page
  during a request.
- **Start and stop of the server.** One lost answer, one slow answer, a restart of 20 s, a real outage. For each, the status line says what
  section (b) asks.
- **Old settings.** Stored choices of today's site and saved workspaces from Step 4 are loaded into the new pages. An unknown value falls
  back to the default and never breaks a page.
- **Keys.** All chords and single keys of Step 4 and Pair Trading work after the change of frame.
- **Access.** axe on all pages in both palettes. Next to it: a walk with the Tab key through every page in the order one reads it; 200 %
  zoom; reduced motion; forced colours; every drag also possible by a click or a key.
- **Phone.** The phone checks run once in WebKit too, because every browser on an iPhone uses it.

### Requests that change something

The fuzz of Q-1 only reads. A second run also creates, changes and deletes: workspaces, chart markers, layout, watchlist, baskets, equities,
research entries, and a backtest campaign that is started and cancelled. It tries the steps in any order. Expected: no server error, an old
revision is refused, a deleted item is gone, and nothing outside its own store has changed.

It runs only on a scratch copy with the network closed, and refuses to start when it finds a live data folder or a live folder of the
trading program. A written list names the addresses that are never called this way: the kill request, everything under `/api/system/exec`,
arming, approving or confirming a Perp model, and every address that starts a refresh or reaches a provider. The same list names the buttons
that no automatic run clicks.

### Parallel use

- For each database with more than one writing program, the real programs' own store code runs in separate processes at the same time, with
  several readers: no lost row, no unhandled "database is locked". One writer is killed in the middle of a write. Afterwards the integrity
  check and the foreign keys are clean, and the write-ahead file is empty again after a checkpoint. By then these are the supervisor store,
  the AI budget store and the experiments store.
- **The shared allowance for language models.** Five parts of the upgrade draw on the same free allowance, through one small database: Steps
  O, R, 8, 8A and the bot that reads new coins. Step O tests two of them on one made-up day (AC-O-29). Here all five run at the same time,
  each as a program of its own, against a made-up provider. No model gets more than its limit per minute and per day, no part takes more
  than its share, and a request that was refused is not counted.
- **The pages:** each one opens in three tabs at the same moment, and then in one tab that is reloaded twice within half a second. After 10
  s every tab shows its main surface, and no message that was not there with one tab. Today `/perp` fails (F36).
- **The lake:** its daily maintenance runs while readers are busy and a second writer tries to get in. The second writer gives up at once
  and says so, no reader gets an error, and the rows are the same afterwards (Step 1, M2 and M7).
- **On the laptop** the programs run as different users. The same test runs there once, on a scratch folder with the same users and rights,
  because CI cannot show a rights problem. The same visit checks that the update script of the laptop still builds the web app after Step
  Q's changes.

### Old files, new code

Test data is always new. The real files were written by many older versions of the code, and on Windows. Nothing shows today that the
finished site can still read all of them (F28 is one that it could not). So the copy that the restore drill of the ops step makes (g2) is
read once on the laptop, in a scratch folder, with the network closed and every collector off: all reading addresses, all pages, and five of
the followed numbers. Nothing may be set aside as unreadable. The key of the encrypted CoinGecko files is not part of the copy (ops spec
e4); the run gets it from the same place as the API and never prints it. For every series the site's own reading code, asked for everything,
must give the same first day and the same number of days as a direct read of the file. For what a page shows, only the page's own range is
compared. The live site is no yardstick here: it is newer than the copy, and short bars are thrown away after some time. The report holds
only counts and file names, never values.

### Memory and speed

- **Switching pages.** Three pairs of pages, one of them Pair Trading and its Timeline. Nodes and listeners are counted after 50, 100 and
  150 rounds, each time after 35 s of rest and two forced clean-ups. The test fails when one of the counts is more than 5 higher than the
  count before it. Today the difference is 0 on all three pairs. The rest is needed: requests keep their time limit for 30 s, which looks
  like a leak while one switches and is none (F23).
- **A tab left open.** The test clock runs through 8 hours of polling on Home, Pair Trading and `/workbench`, with a count after 2, 5 and 8
  hours. The same rule.
- **The server, read by read.** A probe in the test server counts the bytes that are really in use after a clean-up, in Python and in the
  libraries below it. The memory of the process is no good for this, because it goes up and down by 10 MB by itself. All reading addresses
  are asked in 60 rounds, with a count after 20, 40 and 60. The test fails when both steps add more than 0.5 MB. Today each adds 1.1 MB
  (F34); with the repair of QD-29 it is 0.1 MB at most.
- **The server, under load.** Three browsers switch pages without a pause, 120 rounds each, two times. After the second time the memory may
  be at most 10 % higher than after the first. Today: 884 and 925 MB (F34).
- **The other programs** (supervisor, workers, order program) run for weeks on the laptop by then. Their memory is written down in the first
  and in the last laptop run. Growth of more than 10 % a week gets a row in the defect list.
- **Speed.** The JavaScript of a page may grow by 5 KB over Q-0; that blocks. Today the first load is 373 KB for Pair Trading Screen, 374
  for the Pair page, 315 for the Timeline and 114 to 138 for the others. The time until the main surface is drawn is measured in the deep
  set: middle value of five on one machine, more than 20 % slower than Q-0 fails. The time and the size of every API answer are written down
  there too, on the data of real size, with the same margin.

### The server's log is part of the result

Every browser run and every fuzz run ends by reading the API's log. A traceback, or a warning that is not on a short list, fails the run.
The browser cannot see such errors (F15 was there for a long time).

### Strength of the tests

mutmut makes small deliberate errors in Python code and counts how many the tests notice. The first run gives the starting score; it is not
judged.

| Modules | Goal |
|---|---|
| `api/execution/` (limits, sizes, kill switches, ledger) | Every unnoticed error is read. New tests go to the test folder; the package itself is not edited |
| `api/analytics/backtest/validation/`, the cost model of Step 5, the transforms of Step 2 | At least 80 % noticed, and every unnoticed one in a formula, a limit or a comparison is read |
| `api/data/portfolio/`, the pair and anchor calculations | Same |
| Web: `web/lib/format.ts`, the placing of Timeline marks, the key map | One hand run of StrykerJS from a scratch folder; no package is added |

**What this cannot see.** mutmut changes code that exists. It never notices a case that the code forgot. So for the transforms of Step 2,
the validation of Step 6 and the bookkeeping of Step 12 an agent lists the borders from the specs: one value only, a standard deviation of
0, a window over 29 February, a position that crosses zero with a partial fill, a single group of tries. It then names the test of each.
Many exist already: 5,000 random series of fills (PF-G2), 500 random requests (S2-G3), a group of one (H7). Only where none exists a random
test with a fixed seed is added. It needs no new package.

mutmut runs by hand in a cloud container, never on a normal PR and never on the laptop that serves the site. Each run leaves a receipt:
commit, score, list of what was not noticed. A score is not a goal in itself: it says whether the tests look at the code, not whether the
formula is the right one.

**A bug in the order program.** No PR of Step Q touches `api/execution/`. When one of its checks shows a real S1 or S2 there, two things
stop: the closing of Step Q, and every raise of the capital. The repair is a PR of its own, outside Step Q: the owner says yes first, the
failing test comes first, and it gets an outside review. After it Step Q goes on. An S3 or S4 there goes to the owner's list.

**One new safety rule:** Step 11 raises the allowed capital in steps (P3, then P4a, P4b, P4c). The next raise waits until this check of
`api/execution/` has been done on the version that is running, with nothing unread. The owner signs that in the rollout checklist, with the
commit. A later change to the package makes the signature void.

### What runs when

| Set | When | What | Limit |
|---|---|---|---|
| PR set | Every PR, blocking | Static checks, API tests, reading fuzz, browser tests on the present test data, budgets and detectors at 1440 and 375 px in Paper and at 1440 px in Dusk, four states, the followed numbers, the size of the JavaScript | 15 minutes for all of CI |
| Deep set | By hand, with the start button that `ci.yml` already has, or in a cloud container: after Q-2, after each group of Q-3, at the close | Everything at 1440, 1024 and 375 px, both palettes, Quant Mode at 1440 and 1024, the three stories, all states, data of real size, time, late answers, changing requests, random fuzz without a fixed seed, parallel use, memory, speed, WebKit. All clicks as a hand makes them (E-1) | None; it reports |
| Laptop | At the close, after the owner's yes | First run, on scratch folders: separate users, old files. Then the read-only live run, once before and once after the last fixes | Short: one command each |

A case that the random fuzz finds becomes a fixed example in the PR set.

### Outside review

The research proposes a second model from another company for every PR, and variant 1 made it a condition for starting. The study behind it
supports something narrower (section (l)): a reviewer must give **evidence**, and a finding may only be rejected with evidence. So:

- Four fixed moments: after Q-1, after Q-2, after the check of `api/execution/`, and at the close.
- The reviewer is a model of another family than the one that built the work. Models of one family tend to miss the same things.
- A finding names file, line and a failing example. It ends in one of four ways: repaired; shown to be wrong by running code; accepted by
  the owner; written down for later with a row in the defect list. What stays open goes to the owner, in at most ten lines.
- The owner's own outside agent can do this. It costs nothing extra and has already found real errors in this upgrade more than once.

## (f) Files

**New**

- `web/UI-CONTRACT.md`; `web/components/shell/PageHeader.tsx`, `ControlBar.tsx` and `Num.tsx`; one segmented control and tab row;
  `web/lib/format.ts`; `web/lib/pages.ts` (the one list of pages); `web/lib/status-words.ts`; `web/lib/chart-theme.ts`, unless Step 3 has
  made it by then.
- In `web/e2e/`: the folders `budgets/` and `capabilities/`, with one file per page; `promises.json`, `required-texts.json`; one shared test
  base with `humanClick`; tests for the frame, states, late answers, change of width, numbers on screen, memory.
- In `api/tests/`: folders for the three stories, the followed numbers, the fuzz, parallel use and the seams; the test data of real size;
  the snapshot script. For story 2 also a small program that builds the exchange part of the order program with the two addresses of the
  stand-in, one that makes the closed network, and a script that makes a certificate for one run.
- Guards: the steps `ci.yml` must keep, the run lists, the craft rules, the status words. Up to 20 reference pictures.

**Edited**

- `ci.yml`, `web/playwright.config.ts`, `web/playwright.live.config.ts`, `web/e2e/route-inventory.ts`.
- `AppNav.tsx`, `FreshnessStrip.tsx`, `ChartStatus.tsx`, `web/lib/refresh-strip.ts`, `web/lib/live-poll.ts`, `globals.css`,
  `pair-trading.css`, and the page and component files of section (c).
- `api/data/cache.py` (QD-29, the connection of a thread), the two files of QD-24 (type notes only), `web/lib/api/perp.ts` and
  `PerpWorkbench.tsx` (QD-30), `api/analytics/regime/components.py` (REG-04, a listed correction of one text), the answer models of the
  twelve routes of F16. `api/routers/freshness.py` and `api/models/freshness.py`, only if phase R3 of Step R did not bring name and last day
  of each source.
- Of the tests: `api/tests/comparison_e2e.py` (codec and clock), the seeds, and `fake_hl_venue.py` of Step 10 (it learns what section (e)
  lists).
- `api/pyproject.toml` and `web/package.json` with their lock files. Development packages only: Ruff, Schemathesis, mutmut, `time-machine`,
  Biome and `svelte-check`. Of the system tools story 2 needs only `openssl`, for the certificate, and `unshare`, for the closed network.

**Not touched:** `api/execution/`; the database schema of every store; all file formats of the data; collectors and their schedules;
`no_verdict.py`; page addresses and their parameters; the texts of Telegram messages, which belong to the step that sends them; everything
on Step C's protected list, the unused `BtcLegChart.tsx` included (D-35); the live checkout.

**Limits.** No new package in production. No package version younger than 3 days (Step C's rule). No tracked file above 500 KB, pictures at
most 150 KB. The number of CSS lines is reported against Q-0, and growth is explained; it is not a gate, because the old rules stay until
Step C. `CLAUDE.md`, `AGENTS.md` and the router document do not grow (D-12); the router part of `all-context.md` is already 700 bytes over
its limit, so the UI contract is found through its folder and not through a new line there.

**Existing tests that will need a change.** The frame moves things, so tests that name or measure a place will fail. A first search finds
about 15 browser test files (among them `layout`, `contrast`, `freshness-all-pages`, `system-status` and most Pair Trading files) and about
ten unit test files. Each PLAN lists its own. Rule: a test that only says where something is may be updated in the PR that moves it, and
that PR shows the old and the new place. A test that checks a function or a number may not change. A test is never removed to get a green
run.

**Rows for the retirement ledger** (`TQ-n`, removed by Step C and not here): the old status box; the four small format files that
`format.ts` replaces (`chart-number-format.ts`, `format-pairs-value.ts`, `format-regime-value.ts`, `rsi-format.ts`);
`format-unavailable-reason.ts` after the words file; CSS rules without a user; the `measured` values of a budget file, once its page is at
the target; the counts of tools that were dropped.

**Undo.** A page moves to the new frame in one commit of its own, inside a PR that is merged with a merge commit. So that one page can be
reverted alone. Its budget and its inventory stand in files of their own, so the revert meets no conflict there. In one shared file it
would, as soon as a page takes only one line (tried). The PR writes `taken_back` into the budget file of the page (section (b)). The old
frame parts stay until Step C, so a reverted page still has what it needs, and the names of its numbers, which are an earlier commit, stay
too.

## (g) Exit gates

Each gate closes with the command and its output in the final report. The last column says what must make it fail. That is shown once, in
the PR that adds the gate.

| Gate | Pass condition | Planted mistake that must fail |
|---|---|---|
| Q-G1 Tests run | Every browser test file stands in at least one list that CI runs. No test is skipped without a written reason. All run in CI on a production build. Three full runs in a row pass | A test file in no list; a skipped test; a page that is not in the inventory |
| Q-G2 Nothing lost | Every row of the inventory is reachable in at most two clicks, with its key and address as before. Old links open the same view. Required texts are visible. Every promise has a check or the owner struck it | Remove one control; mark the D-33 line as prose that Quant Mode hides |
| Q-G3 Same numbers | Both snapshots (answers of the API; the raw value of every named number on the screen) are the same before and after, except the listed corrections. Each text is what `format.ts` makes of its raw value, in the row and under the head that its name says | Change one number in an answer; give one cell the value of its neighbour; swap two column heads |
| Q-G4 Budget | Every page at its target, or at a value the owner accepted, both for the top and for the visible part of the main surface: three widths, both palettes, Quant Mode at 1440 px. The band of the status line covers nothing. No Pair Trading tab above 6,000 px with data of real size | A row of 60 px above a chart; a worse `measured` value in a budget file; a page that was taken back without the note |
| Q-G5 Readable | All detectors of section (d) at 0 on all pages, with both sets of test data | One planted flaw per detector |
| Q-G6 Nothing hidden in silence | A method setting away from its default shows as a chip. Rows that are left out are counted. On every page | Change the default without a chip; drop rows without a count |
| Q-G7 Status in words | Each row of the status table gives its text with the details closed, and two marked rows at once give the worst one and "+1". The chip for data that was set aside stands beside every one of them. "All data current" never shows before the first answer, nor while a source is switched off. Every code has words. One lost answer never says "not reachable". A refresh never hides a warning | A new code without words; the old waiting time after a failed check; "All data current" in the HTML that the server sends |
| Q-G8 Numbers and dates | The same text in a Dutch browser on Brussels time and an English one on UTC, apart from the local time of UI-60. One number has one text per page. Finished pages call no number function directly | `toLocaleString()` without a language; a second rounding |
| Q-G9 Access | axe finds nothing serious or critical, in both palettes. Controls at least 24 px. On a touch screen 44 px outside a chart, and 24 px for signs inside a chart and links in running text. The keyboard walk and 200 % zoom pass | A button without a name; a control of 20 px |
| Q-G10 Static | Ruff's bug rules at 0. No count above its start value. New files at 0; only for missing dependencies of a hook an exception with its reason may stand in their place (Q-1) | An undefined name; a wrong prop in a typed island; a new colour code; an exception without a reason; an exception for the order of hooks |
| Q-G11 API | No server error, no difference from the description, the changing requests included. Types, routes and allowed methods agree on both sides. No traceback in the server's log in any run | A division by zero on a parameter; a renamed field; a method that CORS refuses; a broken log line |
| Q-G12 Stories and numbers | All three made-up stories reach their end, and at every hand-over of their tables both sides agree. The fourteen numbers agree in all three places | Funding per 8 hours taken as per hour; a date moved by one day at one hand-over; an order number that nobody knows in the signed note; a refused delivery that reaches the lake after all; a healthy source under a word that the order program does not know; the filter for the key taken off the order program's output |
| Q-G13 States, late answers, time | Twelve states, late answers and the matrix of dates pass on every main surface | Remove the check that drops a late answer; use local time in one place |
| Q-G14 Parallel use, old files, memory, speed | Section (e) passes: pages, server and stores. Once on the laptop with separate users, and once on a restored copy of the real files | A second writer that gives up at once on a locked database (planted in a copy of the experiments store); two programs that draw on the shared allowance without a lock; one listener kept in every fourth round; 2 KB kept per request; a database connection that is changed in the middle of a read; `/perp` without its second try after "busy"; 10 KB of extra JavaScript; one Parquet file cut in half in the restored copy |
| Q-G15 Test strength | The goals of section (e). Every unnoticed error in `api/execution/` has been read. Every border on the written list names its test | Turn `>=` into `>` in a copy of a limit check; take the case "standard deviation of 0" out of a copy of a transform |
| Q-G16 Live | The read-only run on the live site gives no new S1, S2 or S3. No request other than GET was sent | A test that tries a POST must be stopped |
| Q-G17 Review and list | Outside review closed. No open S1 or S2, and no open row with a star. One in `api/execution/` closes through a PR of its own, outside Step Q (section (e)). Every other S3 and S4 repaired, or accepted by the owner by name | A row marked "repaired" without a test |

**When they close.** Q-G1 with the early part or Q-0. Q-G7 with Q-2. Q-G10 and Q-G11 with Q-1 (the changing requests with Q-4). Q-G2 to
Q-G6, Q-G8 and Q-G9 per group in Q-3, and once more for all pages at the end. Q-G12 to Q-G15 with Q-4. Q-G16 and Q-G17 with Q-5.

Where a gate of Step 4 says the same for Quant Mode (S4-G1, S4-G10, S4-G11), Step Q extends that test and does not write a second one.

## (h) Entry conditions

| # | Condition |
|---|---|
| E1 | Step 11 is live and signed off by the owner, and part 12C is merged or parked. A step that was not built counts only when the owner has said that it is parked. The same as in Step C |
| E2 | No other PR of the upgrade is open, apart from parked ones |
| E3 | The laptop serves the site (row 8 of the build order), and QD-20 was solved before that move. The live run, the test with separate users and the test with old files need it |
| E4 | The owner has answered section (m) and approved this spec (both done on 23-12-26), and has said go for each phase PLAN |

**The early part** has its own two: the owner's go for its PLAN (the yes on Q-D4 is there), and no open PR that touches the same files. Both
halves are merged before Step 3 starts, and E-1 at the latest before Step 3 closes its gates.

**While the trading program is live**, as in Step C: no merge while it has an open order, or between arming and the first fill.

**If Step 11 takes long.** Q-0 to Q-3 do not need it, because Step 11 changes nothing in `web/`. The owner may start them after Step 8A,
with `/portfolio` last. That is a choice for the owner, not the default.

## (i) Governance: D-51 "Pages that answer first, and checks that run" (approved on 23-12-26)

> 1. Every page answers one question. Its main surface starts within the first screen budget. The numbers in the budget files may get
>    stricter, not looser, without an owner decision.
> 2. A setting that changes how a number is calculated is visible whenever it is away from its default. Rows that are left out are counted.
>    No control, number or panel disappears without the owner's yes.
> 3. A page says in words what is late and since when. A code or a colour alone is not enough.
> 4. Numbers and dates are written by one shared file, in one language, never in the browser's.
> 5. Every test that needs no network and no real account runs in CI. The exceptions stand on a written list with their reason, and a test
>    file that no list names fails. Every visible promise in an approved UI spec has a check, or a line on the owner's list.
> 6. CI may use, next to D-50: Ruff's bug rules, Biome for two React hook rules, `svelte-check`, Schemathesis and Playwright. No formatter,
>    no scheduled job, no paid service.
> 7. The capital limit of Step 11 is not raised until the tests of `api/execution/` have been measured on the running version, with nothing
>    unread. The owner signs this in the rollout checklist, per commit.

Rule 7 is about real money, so it was asked on its own (Q-D8). The owner said yes to all seven.

- **Extends D-50**, which allows only Ruff `F401` and `F841`, Knip and gitleaks in CI.
- **Changes S34-Q4:** Workbench stands in the group Research and not after System (Q-D2). Until Q-2 builds the groups it stands where Step 4
  puts it.
- **Leaves as they are:** D-2, D-12, D-28, D-33 to D-36, D-39, D-40, D-42, D-44, D-47.

## (j) What was taken, and what was not

### From the outside review of r3

The same agent read r3, answered "pass" on condition of five patches, and recommended A on all seven questions. The owner passed both on as
their own decision. All five patches are in. Each part was tried or looked up first, and where that led to another wording, the last column
says so. The proof stands in `background/`.

| # | The review said | Result |
|---|---|---|
| 1 | The exchange library shows the trading key in clear text. That is a danger for Steps 10 and 11, and r3 mentions it only in passing | **Taken** (F32, QD-26, section (k)). Trying it showed more: the filter that Step 10 has for this sees none of the library's lines, and a simple one in the right place could end the order program (F37, QD-31) |
| 2 | Story 2 has three traps on real machines: a start shortly before the full hour, a fixed moment of decision, and an address that needs an administrator's rights | **Taken.** It waits for the full hour. The moment is worked out last, also after the order program itself has started, and in whole minutes, because the rules know no seconds. In place of a clean-up afterwards the test has a network of its own, which leaves nothing behind after a crash |
| 3 | Slow clicks in all tests cost too much time. The test data is made anew for every part | **Taken:** `humanClick` only where the pointer matters, and the test data is made once (28 s measured). The limit itself was not in danger: all clicks slow would cost about 2 minutes in a run of 43 |
| 4 | Three traps: the new database connection, one page taken back alone, and the numbers in section (b) | **Taken.** The connection as we had tried it already does what the review asks; now the rules are written down and it was put under load. A file per page, because in a shared file the revert can meet a conflict. New: the budget test itself would have refused the old numbers of a page that is taken back |
| 5 | Two small points: an exception for one hook rule, and the place of the made-up coin on its joining day | **Taken in part.** The exception needs a guard, because the tool also lets broader ones pass. The coin joins under another rule than the review thought: 11 of 14 days at place 105 or better |

### From the outside review of r2

An outside agent read r2 and gave ten points. Each was tried on the running copy, or looked up in the code and in the step specs, before it
was taken or refused. The list with the proof for every part is in the package (`background/`).

| # | The review said | Result |
|---|---|---|
| 1 | Story 2 cannot run as described: a false clock for the exchange library, no streams for shadow mode, a test program where the site's own feed belongs, a step that needs a terminal | **Taken.** More came to light on the way (F32). One reason was wrong: the false clock did not stop this version of the library. It goes because the real clock is simpler |
| 2 | Story 1 misreads Steps O, 1 and 5 | **Taken:** the owner switches the mode, two deliveries for a correction, a rule that holds the coin. **Not taken:** the lake does not copy Pair Trading's price store (Step 1 puts that off), and `unknown-instrument` means that a name cannot be read, not that a coin has no margin table |
| 3 | Pair Trading loses listeners while one switches pages, a defect of class S2. And the server's memory drifts | **Refuted for the pages:** flat over 400 rounds, and the same number after a rest however long it ran (F23). **Right for the server:** every read of a price file leaves a little behind (F34, QD-29). **Taken:** the stricter limit of 5 in 50 rounds, with that rest before each count |
| 4 | Four ways between steps have no test | **Taken for three:** story 3, the shared allowance, the two costs of one order. The fourth, a workspace that misses a series, is tested by Steps 3 and 4 |
| 5 | Four pages miss the budget in our own trial, and nobody says how they will meet it | **Taken:** section (c) now names what makes the room, page by page, and all of it was tried. **Not needed:** hiding the market bar in Quant Mode, and a higher limit for the Pair page on the phone (it starts at 307 px) |
| 6 | Three kinds of control fall between the rows of the table | **Taken** as three rules (section (b)) |
| 7 | CI will take too long; two undefined names wait too long; the names of all numbers in one PR | **Taken:** one build for all parts, the names repaired in E-2, numbers named page by page. **Not taken:** there are no blocking calls in routes (all four findings are in test files), and numbers are not named for a few chosen places only, because swapped columns would go unseen |
| 8 | "No edit in `api/execution/`" and "nothing open" contradict each other | **Taken** (section (e), Q-G17) |
| 9 | Tests for border cases, a reviewer of another family of models, three missing rows, three rows of the audit | **Taken.** Border cases only where no test exists yet |
| 10 | About 30 PRs in place of 45, and no `ty` | **Taken:** 32, and one page can still be taken back alone |

### From the four sources

"V1" is the spec of an outside agent, "V2" our own first version (r1).

**Taken**

| Idea | From | Section |
|---|---|---|
| A step of its own after 12C and before Step C; the table beside Step C; ledger rows with their own prefix | All; the table from V1 | (c) |
| One question per page | Research, V1, V2 | (b) |
| Controls sorted by what they change; the kill request never moved | V2 | (b) |
| Settings away from their default as chips; hidden rows counted | V1, V2 | (b) |
| One frame, and the status box as one line, the same as Step 4's | V1, V2 | (b), Q-2 |
| One file for numbers and dates, one segmented control, one chart theme for both chart libraries | Research, V1 | (b), Q-2 |
| Four menu groups, the label "Cointegration", the phone bar with a sheet | Research, V1 | (b) |
| The flaws of the live site with a fix each | Audit, V1 | Appendix A |
| Browser tests repaired early; a guard on the run lists; a production build in CI | V2, research | Early part |
| Inventory of controls and snapshot of answers | V2 | Q-0 |
| Fuzz with rules of our own (no infinity, no traceback, no folder names); routes, methods and types compared | Research, V1 | Q-1 |
| Test data of real size | V2; a profile of its own, from the reviews | Q-0 |
| Follow a number; states; the list of what is never clicked or called | V2 | (d), (e) |
| Requests that change something, as a sequence with old revisions | Research, V1 | (e) |
| Late answers; console errors caught from before the page opens | Research, V1, V2 | (e) |
| Defects with one cause in one PR; cause first, failing test first, smallest repair | Research, V1, V2 | (d) |
| One target per round, with a log | Research, V1, V2 | Q-3 |
| A planted mistake for every gate | All | (g) |

**Taken in another form**

| Idea | From | Now, and why |
|---|---|---|
| 72 px above the data; 60 % and 72 % of the screen for data | Research, V1 | A budget per kind of page, taken from a trial. The original numbers cannot be reached with the approved split of the Pair page |
| At most six controls, the rest in "Filters (n)" | Research, V1 | Six **groups**. Only method settings go under More, and they show when they are not at their default |
| `PRODUCT.md`, `DESIGN.md`, a rules folder and a hook for Claude | Research, V1 | One file in `web/` for all agents, and tests in CI. Other agents do not see a Claude hook. Several colour values in V1's text are not the site's |
| `web/openapi.json` in the repository, with generated types | V1 | Built inside the test. The file is above Step C's size limit, and types that are made only in CI would break the build on the owner's computer |
| Biome and `svelte-check` at zero from the first day, and `ty` | V1 | Two counts that may only fall, from 124 and 129. `ty` is not used: 1,661 messages, and the other checks find the same kinds of real bugs |
| The word check for verdicts on every route | V1 | Stays on its routes, plus `/workbench`. Elsewhere it fails a healthy site |
| Memory: 200 rounds, not above the start | Research, V1 | 150 rounds, counted after a rest, with a rule that a healthy site passes (F23), plus 8 hours of an open tab |
| 50 reading processes on the databases | V1 | The real programs with their real code, and one killed in the middle |
| 80 % on eight modules in two languages | V1 | A first measurement, then 80 % for calculations. For the order program every unnoticed error is read |
| A second model from another company for every slice, and as a condition for starting | Research, V1 | Four fixed reviews that must bring evidence, by a model of another family than the builder's |
| Three attempts at a repair | Research, V1 | Two, the project's own rule |
| Nothing open down to "medium" | V1 | Nothing open that is wrong or broken. The rest may be accepted by name, so the step can end |
| Evidence column with its own scrollbar beside the Pair chart | V1 | Evidence below both columns, at full width. No box that scrolls inside the page |
| Tables as cards on a phone | Research, V1 | The first column stays and the rest scrolls, so rows can be compared |
| One time zone for the whole site | V1 | Market days in UTC, clock times in Brussels time, each with its name (UI-60 stays) |
| `/regime` shows the last value instead of "no value" | V1 | It says both: no value for this day, and the last one with its date |
| One table of all measures on Conditions | V2 | The approved drawings of 7.4 stay and get numbers |
| "No page slower than before" | V2 | Middle of five measurements, 20 % margin |

**Not taken**

| Idea | From | Why |
|---|---|---|
| A clutter score from pixels as a gate | Research, V1 | It ranks these pages wrongly (F25) |
| `/onchain` as the page that needs nothing | Research, V1 | Its chart starts at 717 px live, with 31 controls above it |
| "Top 5 leaders and bottom 5 laggards"; "most dispersed pairs" on an empty page | V1 | The app would choose for the reader: a verdict on a monitoring page (D-2, D-40) |
| Momentum on `/screener` | Research, V1 | The momentum spec forbids it there; D-44 |
| Statistics of tries on `/workbench` | V1 | D-40: no backtest statistics on that page |
| Lines at one and two standard deviations on `/pairs/[a]/[b]` | Audit | Thresholds on a monitoring page. The spread gets a crosshair and a readout instead |
| New shapes and colours for the Timeline's signs | V1, audit | Frozen: the shape alone carries the kind, and hue belongs to the legs. The key was wrong, not the chart (F9) |
| Fewer panels on the Pair page | V1 | Context, Activity and Events would have no place left |
| Three stages instead of six tabs | Research, V1 | Reverses a choice of the owner. The rows above the tabs cost more than the tabs. The owner kept the six (Q-D1) |
| Removing replaced parts within Step Q | V1 | Step C does it, with its four proofs |
| Hypothesis tests for the formulas of Steps 1 to 12 | Research, V1 | Those steps already bring them. Step Q measures how strong they are, and adds one only for a border that no test covers |
| Import bans through Ruff | Research | Guard tests already read all imports |
| Formatters; nightly jobs; Playwright's "Healer"; browser tools as a dependency | Research | D-50; D-36; a tool that repairs a test until it passes is what must not happen; not needed |
| A new colour rule for danger on `/portfolio` | Research, V1 | Step 12 already asks for text, a sign and an outline |
| The research's repair list for the specs | Research | Done in the audit of 22-12-26 |

## (k) What other documents must change

The owner approved this spec on 23-12-26, and these changes were made the same day on all
spec branches (handover section 15). The table stays as the record. No PLAN and no build follows from them without the owner's go.

| Document | Change |
|---|---|
| Handover section 2 | New row 11: "Step Q, after Step 11 and 12C". Step C becomes row 12. A row of its own for the early part (E-1 and E-2, about 8 PRs): any time after the owner's go, at the latest before Step 3. Step Q in the status table: approved, no PLAN yet |
| Handover sections 4 and 7 | The seven answers of section (m), all A. New rule: a step that adds a page writes down its question, its main surface and a budget file for it |
| Step C, E1 | Add: "and Step Q is closed" |
| Step C, C0 | The snapshot script exists, on the seed that Step C names; the baseline is taken after Step Q |
| Step C, C8 | The build step, the route guard and the guard on `ci.yml` exist; Step C adds its own rules to them. Knip and the size guard know the files of section (f) |
| Step 3 | Its PLAN creates `web/lib/chart-theme.ts`, because the new library needs its Dusk colours from somewhere (F26; Q-D3). Gate S3-G5 names four pages whose tests are in no run list today; E-1 brings them back first |
| Step 4 | S4-G7 expects `perp-label-scope.spec.ts` "unchanged and green". That means the file as it stands on `main` since PR 355, which repaired it and moved one of its tests into the unit tests. S34-Q4: Step 4 puts the entry for Workbench after System, as approved, and Q-2 moves it into the group Research (Q-D2). After the owner's yes at the preview of Q-2: the page's name and the status in words in the 28 px line of (a)3 |
| Step R, phase R3 | The status answer carries name, state, reason and last day of each source, so that a page can name what is late. For six data sets the table of phase R1 holds them; for the others they come from the data set itself. For "failed, and nothing to show" no new word is needed: `unavailable` of today stays |
| **Step 10, (b)** | **The filter for keys (F32, F37).** (1) It sits on the whole output of the order program, that of Python and that of the library, before anything reaches a file or the journal. In Python's logging, where the spec has it now, it sees none of the library's lines. It masks every run of 64 hex digits, as the spec says already, with or without `0x`. A key with a typing mistake is no such run: `keys.load` refuses it before anything else, and its message names the variable and never the value. The masking of alerts stays. (2) The filter can neither end nor block the program, and it also protects the program from a full disk of the log and from a launcher that has gone. F37 names a way that was tried on Linux. The PLAN picks the way, and tries it on Windows too when phase 1 or 2 is to run on the owner's PC. (3) Only one function unwraps the key and builds the exchange client. A guard allows no log call, no `print` and no turning into text in it |
| **Step 10, E6** | Today this gate searches the log of phase 1 afterwards. It also gets these cases in CI, with a made-up key. For the key: a setting is printed on purpose; the start fails in five ways (a wrong letter in the key, a letter too few, an unknown setting, a value of the wrong kind, a wrong argument); an error that holds a setting is raised and not caught; the program is stopped the hard way. In none of them does the key, or the mistyped one, stand in the caught output, the ledger or an alert. For the filter: it is killed, frozen, told to stop together with the program, its disk is full, its reader has gone. Each time the program lives on, and on a stop it still takes back its open orders. Planted mistakes: without the filter the test finds the key; with a simple filter the program ends |
| **Step 11, (b2) and L6** | The same for the keys of the real account. L6 names the library's own output, the failed starts and the stop of the service, and it also runs once on the laptop, where the journal takes the output. The service table gets `KillMode=mixed`, so that a stop goes to the order program alone. All before the first live start |
| Step 11, rollout | The rule on raising the capital limit in the rollout checklist (D-51 rule 7, Q-D8) |
| Steps 3, 4, 6, 8, 12, O and the momentum spec | One line each: the page's question from section (b). No change of scope |
| Pair Trading and Timeline specs | Now: the first tab is called "Coins", and the six tabs stand in two groups (Q-D1). The other changes from "Approved places that would change" only after the owner's yes at a preview |
| Governance draft, README | D-51 as approved, and this file |

**Done already, on 23-12-26.** Six gaps between other steps did not have to wait for this spec. They are closed on all spec branches (specs
tree `97e53c88`), which is newer than revision 6. None of them changed a scope or needed an answer from the owner. The seventh, the key in
the output, is in the table above.

| Gap | Now |
|---|---|
| F28, the store that works on Windows only | Ops spec e4: a codec that works on every system, its key among the secrets (e1), a conversion on the old PC in memory, and read checks after the move (h5). The five browser tests stay with E-1 |
| F31, a report without a dossier | Step 9, "Rule set", and Step 11 b5, point 4: a file whose hash stands in the signed rules, only for the newest report of a campaign, and only when it clears and counts every try |
| F29, simulated fills | Step 12 (j): one message for a simulated fill and one for simulated funding, joined by the order program's own number of the order, and a key of its own for the paper program |
| F32, the exchange library, without the key | Step 10, X3, V4, a1 to a5, (b), E5 and E8: written for the installed version. Two addresses that only tests and one drill may pass, a stand-in that answers orders on its stream, one agent wallet and not two, and a test of shadow mode that looks where orders really go. Step 11 L7 the same |
| F33, two formulas | Step 12 (j) and Step 11 (c): the side of the order in every term, and two names for the part that was not filled |
| F35, words that one step did not know | Step 9 F5 and E10, Step R (e): today's words stay as they are, the six of Step R stand beside them in a field of their own, and the worse of the two counts. A test walks through Step R's list, so a new word without a place in it fails |

## (l) How strong the evidence is

| Claim | Strength | Remark |
|---|---|---|
| Start values, live and with test data | Strong | Measured twice, with different tools. Scripts included |
| Budget numbers | Medium to strong | From a trial on a running copy: 17 views at three widths, 8 in Quant Mode, and no row above the data cut off. Not from built pages. Three of those confirm or change them (Q-2) |
| F23 and F34, no leak in the pages and a small one in the server | Strong | Pages: 400 rounds, and counts after a rest. Server: bytes in use, today and with the repair, side by side. How fast it grows on the live site was not measured: that depends on the length of the files and on how often they are read |
| F32, a stand-in for the exchange | Strong | Prices, funding and one filled order went through the real library, version 1.231.0. Not tried: a whole trading node, a cancel, and the account archive against the stand-in |
| F32, the trading key in the output | Strong | 13 cases with the installed library and a made-up key. The filter on the whole output was tried on Linux, with an error that nobody catches and with a hard crash. Not tried: Windows, and a start against the real exchange |
| F37, an output that cannot be written | Strong | 34 runs with the installed library: no filter, a simple one, and one that survives. Not tried: Windows, and a real stop of the service on the laptop (the test sends the same signal to all processes) |
| Story 2 in a closed network | Strong here, not checked on GitHub | Tried in our container as administrator and as a normal user, with the real exchange library and after a hard stop. That GitHub's machines allow it with `sudo` follows from their documentation |
| F28, the store that works on Windows only | Strong | Tried on Linux, and so was the repair of the five tests with a test codec. The real codec of the ops spec is not built yet. What the owner's PC holds in that store was not looked at |
| F30, the same answers with a standing clock | Strong | Two separate runs, compared field by field. The browser tests themselves were not run on a standing clock |
| The three stories can be built as described | Medium | Every hand-over was checked against the specs of both steps, and once more after the outside review. None of these programs exists yet |
| 32 PRs, 15 minutes of CI | Weak | Estimates from today's numbers. Measured are only the parts: 43 minutes for the normal run, 28 s for the test data |
| Appendix A | Strong to medium | Each flaw checked against its picture, and against the code where the code can show it. Not opened again on the live site |
| Place and grouping matter more than decoration | Medium | Long-standing findings on grouping and memory. "Four groups" and "six groups" are guidelines, not laws |
| A certain split between left and right is best | Weak | The study cited had 42 and 40 students who counted icons on simple dashboards. In its second part the differences in interaction were not significant. 68/32 stays because the owner chose it |
| One target per round | Weak to medium | The paper turns pictures into web pages. The average gain is 1.2 points. Strong models ruined a page less often (12.8 % of the time and not 18.9 %), another family of models more often. It costs nothing |
| Review by several models | Weak | On 100 PRs: 0.495 for one reviewer, 0.503 for two side by side, 0.457 for a critic without an evidence rule and 0.533 with one, at about 4.5 times the tokens. That supports the evidence rule, not a second company |
| Clutter score agrees with people (r = 0.92) | Not checked | The paper could not be opened. A simple version failed on this site (F25) |

## (m) Owner questions, all answered

**The owner chose A on all seven, on 23-12-26.** With that this spec and D-51 are approved, all seven rules of it. It is no go for a PLAN or
a build. The last column is kept for the record.

| # | Question | Decided (A) | Not chosen (B) |
|---|---|---|---|
| Q-D1 | Pair Trading: six tabs or three stages? | **Keep the six tabs**, in two groups that one can tell apart: finding (Coins, Pairs, Co-movement) and background (Conditions, Headlines, Coverage). The first tab, Screen until now, is called "Coins". The room comes from the rows above them | Three stages, with Conditions and Coverage in side panels. Reverses the choice of 12-12-26 |
| Q-D2 | Menu with 15 pages | **Four groups** with small headings; `/pairs` is called "Cointegration"; Workbench moves to Research | One flat list, as approved on 22-12-26 |
| Q-D3 | Plots, menu and sliders in Dusk | **All dark** | Bright plots stay where they are |
| Q-D4 | Early part: the browser tests before Step 3, and the bugs that show something wrong today | **Yes to both**, about 8 PRs. Nothing else of Step Q happens before the end of the upgrade | Wait for Step Q. Steps 3 and 4 then cannot fully pass their own gates, and the wrong and unreadable numbers of Appendix A stay on the site until then |
| Q-D5 | Outside review | **The owner's outside agent, at four fixed moments**, with a model of another family than the one that built. Every finding with file, line and evidence | At every PR, or not at all |
| Q-D7 | D-51 (rules 1 to 6) and the place in the build order (row 11, Step C becomes row 12) | **Approved** | Change it |
| Q-D8 | Rule 7 of D-51: raise the capital limit of Step 11 only after the strength of the order program's tests has been measured | **Yes.** One run and one reading per raise, for the one part where a missed error costs money | No. Step 11 keeps its own conditions only |

Q-D6 of r1 (reference pictures) is no longer a question: up to 20 small ones, about 3 MB in total.

## (n) Terms and older decisions

| Term | Meaning |
|---|---|
| The site | A private, self-hosted research site for crypto and shares, for one user. FastAPI (Python) with SQLite, DuckDB and Parquet; Next.js 15 and React 19; charts in 12 Svelte islands with LayerChart, from Step 3 also Lightweight Charts |
| Big upgrade | Steps G, R, O, 1 to 12, the momentum factor (MF), Step V (beside Steps 1, 6, 7 and 8) and the move to a Linux laptop (ops). Then Step Q, then Step C |
| Phase PLAN | The detailed plan of one phase. It is written only after the owner's go |
| Main surface | The one element that answers the page's question. Marked `data-primary` in the code |
| Paper, Dusk | The light and the dark palette |
| Quant Mode | A dense view without menu, from 1024 px wide. Today on Pair Trading, after Step 4 on all pages |
| Leg | One of the two coins of a pair: the long leg and the short leg |
| L1, L1b | Strips in the Timeline: market series above, relations between two coins below |
| Test data | The made-up data set for the browser tests |
| Planted mistake | A deliberate error that shows that a check works |
| Stand-in | A small program that answers like Hyperliquid, on the same machine. Nothing leaves it |
| Closed network | A small network that a test makes for itself. It has one address and no way out, and it ends with the test |
| Listener | A piece of code of a page that waits for an event. A page that forgets to remove them gets slower: a leak |
| Retirement ledger | The list of temporary or replaced parts that Step C removes |
| K1 to K12 | Step C's list of what may never be removed |
| S3-G5, S4-G7, H1b, M2, PF-G2 and the like | Exit gates and rules in the specs of Steps 3, 4, 6, 1 and 12 |
| TT-1 to TT-77 | The 77 frozen functions of the Timeline. TT-63: on a phone every sign is at least 24 px |
| D-2 | Pages show data, never a verdict such as "bullish" or "buy" |
| D-12 | Size limits for the documents that agents load at every start |
| D-33, D-34 | Two narrow exceptions to D-2: signals inside the Perp section, and the instrument on Home that the owner sets up |
| D-35 | A chart that is not used stays in the code because the owner wants it back later |
| D-36 | GitHub runs no scheduled jobs |
| D-40 | All pages are monitoring pages, except `/backtest`, `/research/*` and `/workbench` |
| D-42 | The program that places orders is separate from everything else. It trades BTC and ETH only, and long only |
| D-44 | Where past returns of a coin may be shown: Pair Trading and `/equities` |
| D-47 | `/portfolio` shows the owner's own account. It places no orders. Its one control over the trading program is the kill request of part 12C |
| D-50 | Rules for removing things, and which tools CI may use |
| UI-2, UI-46, UI-47, UI-58 to UI-60, UI-63, UI-64 | Pair Trading: colour belongs to the legs; headlines in a tab, counted by a line in the frame; market bar in one or two lines; no tab above 6,000 px with the test data; chart within 400 px; times in UTC, with the device's local time added in the readout; registry one line per venue; closed parts in the drawer |
| QU-2, QU-3, QU-6 | Pair Trading: resizable 68/32 split; six tabs; Quant Mode |
| S34-Q4, S34-Q5 | Workbench is one entry in the menu; Quant Mode does nothing below 1024 px |

## Appendix A. The 91 flaws of the live audit

The owner's audit of 22-12-26 looked at the live site at 1440 x 900 and at 390 x 844, in both palettes. Its summary counts 99 flaws, 10 of
them P0, its highest class. Its list names 91, 11 of them P0; those carry a star here. Each one was compared with its picture and with the
code, and where that left a doubt it was repeated on the running copy.

- **Verdict.** *Real:* as described. *Partly:* something is wrong, but not what the audit says, or a part of the remedy exists already. *By
  design:* approved that way; the row says what still gets better. *Not real:* 1.
- **Severity** is this spec's own (section (d)), not the audit's.
- **Star.** Repaired in any case, whatever its severity here.
- **Where.** E-1 and E-2: early part. Q-2: shared parts. 3.2: group 2 of Q-3.

Count: 71 real, 15 partly, 4 by design, 1 not real. 4 are S1, 9 are S2.

| # | What the audit saw | Verdict | Severity | What Step Q does | Where |
|---|---|---|---|---|---|
| **Whole site** | | | | | |
| GLB-01 | Menu ends at 900 px on long pages, empty strip below it | not real | - | Nothing. The menu stays in view while scrolling, tried on 19 views in three window sizes. The strip exists only in a picture of a whole page. A test keeps watching, because the menu is rebuilt | - |
| GLB-02 | Status box of 115 to 240 px with help text on every page | real | S3 | One status line in the title row, help text under Details | Q-2 |
| GLB-03* | Phone: menu cut off at "Na"; first screen without data | real | S3 | 48 px bar with a sheet. Every page has an order for the phone, so that its data starts within 400 to 450 px | Q-2, 3.2 |
| GLB-04 | Dusk: light menu, white dial, blue sliders | real | S3 | Menu, plots and sliders follow the palette (Q-D3) | Q-2 |
| GLB-05 | Three places called Pairs or Pair | real | S3 | `/pairs` is called Cointegration, in the menu and as its title (Q-D2) | Q-2 |
| GLB-06 | Small coloured dots without explanation, 15 times on a page | real | S4 | Grey and quiet when all is well; when not, words beside the title | Q-2 |
| GLB-07 | Time zones and forms of dates mixed on one screen | real | S3 | The rules for dates; every clock time names its zone | Q-2 |
| GLB-08 | Errors in the browser console on three pages | real | S3 | The drawing error goes: a width can no longer be negative. The 404 is a question to a part that Step 2 builds, and ends there | E-2 |
| GLB-09 | Buttons and tabs show "on" in three ways | real | S3 | One segmented control, one tab row | Q-2 |
| **Pair Trading, frame and Screen** | | | | | |
| PT-01* | Seven rows above the chart | real | S3 | Five rows, which finishes the approved sketch 4.1. Chart at 330 px at the latest | Q-2, 3.2 |
| PT-02* | Screen, Conditions, Headlines and "live" stand there twice | real | S3 | Conditions button only where the tabs are not on the screen. The link to Headlines becomes the count in the tab. "live" once. The first tab is called Coins (Q-D1) | 3.2 |
| PT-03 | "As known on" with a date field always in the header | real | S3 | Small text "as known on: live" that opens the field. A chosen date always shows | 3.2 |
| PT-04 | 54 grey lines; outliers cut off and listed in four lines of text | partly | S3 | They are cut on purpose, so that the others stay readable. New: touched and filtered lines stand out, as the legs and BTC do today. A cut line ends in an arrow with name and value. "Full range" under More | 3.2 |
| PT-05 | Scatter: 55 dots without names, placed above the chart | real | S3 | It takes the place of the chart. Names where there is room, always for the legs and BTC | 3.2 |
| PT-06 | 303 buttons; "of 54 coins" in every row; range picture without a key | real | S3 | Buttons keep their words and lose their borders. The phrase stands once in the column head, with a small key | 3.2 |
| PT-07 | 14 coins without a price between the others, with active Long and Short | real | S2 | Buttons off, with the reason. Later these coins fold into one counted line; "show" puts them back in their own place, because the order of the list is approved. Drawer and Timeline stay open to them | E-2, 3.2 |
| PT-08 | Nine lines about the registry above the table | by design | S3 | Approved as UI-63. Moves to Coverage with a link (owner decides) | 3.2 |
| PT-09 | Column groups 1,100 px down and away from their table | real | S3 | Directly above the head of the table; both stay in view while scrolling | 3.2 |
| PT-10 | "renamed from" doubles the height of a row | real | S4 | A small mark; the text in the drawer | 3.2 |
| PT-11 | Drawer opens with all parts closed | by design | S3 | Closed on purpose (UI-64). Each closed part shows its key figure in its heading (owner decides) | 3.2 |
| **Pair Trading, other tabs** | | | | | |
| PT-12 | Pairs: empty; the button for 30 coins seems dead; sentences in cells | partly | S1 | The button works, but the old answer stood there without a sign (F7). It is marked at once. Then: rows of one line, a short number in the column, the chosen coins folded as "30 coins (edit)" | E-2, 3.3 |
| PT-13* | Matrix of 69 by 69 without names | real | S2 | Names on both sides, always in view, as promised in 6.8. Cells of at least 13 px; where they do not fit, the matrix scrolls sideways and the names stay. All coins stay the default, those with little data hatched, as approved in 7.3. A filter by narrative and a switch "Hide 14 coins without a price" give fewer cells of 22 px and more. A real colour key | 3.3 |
| PT-14 | Conditions repeats the bar above it; uneven grid; strips without numbers | real | S3 | No bar on this tab. An even grid. Lowest, middle and highest value under each strip | 3.4 |
| PT-15 | Headlines: 7,049 px, coins outside the list, no search | partly | S3 | "20, then Show 20 more" exists. New: at most two lines per item, coins outside the list behind a count, a search field | 3.4 |
| PT-16 | Coverage: 6,665 px, "source not approved" 207 times | partly | S3 | The tab stays, because it explains missing data. A phrase that holds for a whole column stands once, in its head. Filter "only gaps" | 3.4 |
| **Pair Trading, Pair page** | | | | | |
| PT-17* | Small timetable starts today; the past is 3 px wide | real | S2 | 45 days back and 45 ahead, as on the Timeline page. Later events counted, with a link | E-2 |
| PT-18* | Spread z: three flat strips without axis, bins without labels, another period without a word | partly | S2 | Only the bin of today is outlined and named. New: 48 px per strip, each with lowest, highest and last value; labels under the bins. The period is stated, with a button for the bar size that covers the chosen one | 3.5 |
| PT-19 | Right column empty for 1,500 px | real | S3 | Leg evidence and timetable below both columns, at full width | 3.5 |
| PT-20 | "in the Headlines tab" at the bottom, the tab far above | partly | S2 | The words are links, and they do open the tab, but the page does not move: the tab is 1,800 px higher. The page goes to the tab | E-2 |
| PT-21 | Five narrow tabs that overlap in meaning | partly | S4 | The five stay, each holds something else. The first line of each says what | 3.5 |
| PT-22 | Width switch below the chart; vague "Anchor here"; mixed decimals; bare empty page | real | S2 | "Anchor here" works by hand and names its date (F27). Switch in the bar, as promised in 7.7. Fixed decimals per column. The empty page says in one line how to choose a pair, with a link to the coin table, and lists up to five pairs that were opened last in this browser | E-1, 3.5 |
| **Pair Trading, Timeline** | | | | | |
| PT-23* | Ten rows of controls; 40 px of chart visible | real | S3 | One bar, the rest under More, Export in "⋯" | 3.6 |
| PT-24* | One sign for several kinds of event in the key | partly | S2 | The key drew other signs than the chart (F9). It takes the chart's own, shows only the kinds in view, and explains filled and open on one sign. The shapes stay frozen | E-2 |
| PT-25 | 500 px of empty canvas; empty lanes | partly | S3 | The void appears only in a picture of the whole page, because rows are drawn while one scrolls. Real: lanes without events in view fold into one counted line (owner decides) | 3.6 |
| PT-26 | List of events opens with "2026-Q4", "0.00 %" and bank notices | real | S1 | "<0.01 %". The list opens at today. Notices without a coin of the list behind a count | E-2, 3.6 |
| PT-27 | 404, cut elements, letters below 11 px | partly | S3 | The "cut" elements are texts for screen readers. Letters of 10 px become 12 px. The 404 ends with Step 2 | 3.6 |
| **Home** | | | | | |
| HOM-01 | The cards miss three pages | real | S3 | One list of pages feeds Home, menu and phone | Q-2 |
| HOM-02 | "API server unreachable" while the server is fine | real | S2 | Cause found: one lost answer gives red text for two minutes (F4). A second try after 5 s | E-2 |
| HOM-03 | Owl and dial take 1,100 px | real | S3 | The owl becomes a small row; the instrument stands on the first screen. The instrument's part is closed by Step V, phase V-2 | V-2, 3.9 |
| HOM-04 | White dial in Dusk | real | S3 | Follows the palette (Q-D3). Closed by Step V, phase V-2 | V-2 |
| HOM-05 | Two closed parts and a button without a group | real | S4 | One heading: "Records of the instrument" | 3.9 |
| HOM-06 | Heads of three columns above one column | real | S4 | The heads go | 3.9 |
| **Screener and Equities** | | | | | |
| SCR-01 | No price on the cards | real | S3 | Last price with unit and time | 3.7 |
| SCR-02 | Rise and fall look the same; "-0.0%" | real | S3 | "0.0 %" without a sign. A small neutral bar left or right of a middle line; no red and green | E-2, 3.7 |
| SCR-03 | No visible way to add a coin | real | S3 | Button "Edit coins": add, remove, regroup. Today the form hides behind "Regroup" | 3.7 |
| SCR-04 | Brown line, blue line and dot without a key | real | S3 | One line with a key above the cards | 3.7 |
| SCR-05 | 17 similar lines; key breaks over two lines | partly | S3 | Names at the line ends, and fading of the others, exist. New: the box with the same names above the chart (125 px) folds away; a line is switched at its name | 3.7 |
| SCR-06 | Drawing error in the console | real | S3 | See GLB-08 | E-2 |
| SCR-07 | Not visible how a group is sorted | partly | S3 | There is no lasting sort: the buttons arrange the cards once and save that order. They say so: "Arrange by", and then "by %, 18:52" | 3.7 |
| SCR-08 | Phone: toolbar in three uneven rows | real | S3 | Two controls and More | 3.7 |
| EQ-01 | Same as the coin cards | real | S3 | The same parts and repairs | E-2, 3.7 |
| EQ-02 | Licence text touches the toolbar | real | S4 | Space of the frame | 3.7 |
| EQ-03 | 240 px of banners | real | S3 | Status line. The licence keeps one visible line, the rest under Details | 3.7 |
| EQ-04 | Drawing error in the console | real | S3 | See GLB-08 | E-2 |
| EQ-05 | No visible way to add a share | real | S3 | Button "Edit shares" | 3.7 |
| EQ-06 | Not visible how a group is sorted | partly | S3 | See SCR-07 | 3.7 |
| EQ-07 | Dollars, points and ounces without a unit | real | S3 | Unit beside the price | 3.7 |
| **Narrative** | | | | | |
| NAR-01 | Which of the four tabs is open cannot be seen | real | S3 | The shared tab row. The state is in the code today, not on the screen | Q-2 |
| NAR-02 | Discovery loads for long without a sign | partly | S3 | The words "Loading discovery..." exist. Q-0 measures why it takes long, and that gets repaired. The place of the table stays reserved, so nothing jumps | 3.10 |
| NAR-03 | White box for one name | real | S4 | The name at the end of its line | 3.10 |
| NAR-04 | Clumsy button to open a row | real | S4 | A normal row with a small arrow | 3.10 |
| NAR-05 | "membership as of" stands loose | real | S4 | The date goes into the heading of the table | 3.10 |
| **Regime** | | | | | |
| REG-01* | "no value" beside "coverage 100 %" | by design | S3 | Both are right (F6), but the page does not say why. The cell shows the latest value with its date, and "none for 22 Dec yet". That value is the one used in the index. Nothing is carried forward in silence | E-2 |
| REG-02 | Row of eight readings without order | real | S3 | Separated cells | 3.8 |
| REG-03 | Chart of BTC dominance three quarters empty | by design | S3 | The shared time axis stays, so that charts can be compared. The empty part says from when data exists | 3.8 |
| REG-04 | Markdown signs in the text | real | S4 | Removed | E-2 |
| REG-05 | The same "Stale" message three times | real | S3 | One line that names the three charts; their dots stay | 3.8 |
| REG-06 | Charts of 110 px | real | S3 | At least 150 px | 3.8 |
| **Bitcoin Context** | | | | | |
| BTC-01 | Six to eight decimals | real | S1 | Shared numbers in one language. On the owner's screen "841,644277" reads as 841 thousand | E-2 |
| BTC-02 | 4,202 px; the same remarks four times | real | S3 | One part "How this is built" | 3.10 |
| BTC-03 | Date slider hardly visible | real | S3 | A handle that carries the date | 3.10 |
| BTC-04 | Brussels time and UTC mixed | partly | S3 | The market day is a UTC day on purpose. Each time says its zone | Q-2 |
| **On-chain** | | | | | |
| ONC-01 | "Methodology" does not look clickable | real | S4 | The shared sign for Details | 3.1 |
| ONC-02 | Key says "before launch" for a period that is not on the screen | real | S4 | The key shows what is in view | 3.1 |
| ONC-03 | One chain presses the others together; names crowd | real | S3 | Names keep a distance. A chain can be hidden with its button already; the button says so | 3.1 |
| ONC-04 | Three boxes only for "Source unavailable" | real | S4 | One line that names the three | 3.1 |
| **Pairs (Cointegration)** | | | | | |
| PRS-01* | Columns run into each other: "0.000330.040" | real | S1 | Space between columns | E-2 |
| PRS-02 | 153 rows without search or sorting | real | S3 | Search, sorting, the whole row is a link, "show more" | 3.8 |
| PRS-03 | Not clear how it differs from Pair Trading | real | S3 | One line and a link on both pages, and the new name | 3.8 |
| PRS-04 | Page of one pair looks raw | real | S3 | Aligned table, crosshair and readout. No lines at one or two standard deviations (D-40) | 3.8 |
| PRS-05 | The same remark beside dozens of rows | real | S4 | A short mark, explained once above the table | 3.8 |
| **Perp** | | | | | |
| PRP-01* | No chart on the first screen | real | S3 | The frame and More: 252 px in the trial, 890 before | Q-2 |
| PRP-02 | Four wide select boxes | real | S3 | Under More | Q-2 |
| PRP-03 | Funding as "4.000e-4", three lines in 120 px | real | S3 | "0.040 % per day", the sum of that day's payments. The pane gets at least 160 px | E-2, Q-2 |
| PRP-04 | Addresses and codes under every chart | real | S3 | One line with source and time, the rest under Details. Credits that a licence asks for stay | Q-2 |
| PRP-05 | "0.4646994 annualized fraction" | real | S3 | "46.5 % per year" | E-2 |
| PRP-06 | "Liquidations: source not yet approved" as loose text | real | S4 | Under Details | Q-2 |
| **System** | | | | | |
| SYS-01 | Last column cut off at 1440 px | real | S2 | The table fits. Today it is 1,201 px wide in a space of 1,160 | E-2 |
| SYS-02 | 6,446 px, nothing can be folded | real | S3 | Healthy rows folded with their count | 3.9 |
| SYS-03 | No filter for problems | real | S3 | Problems first. A switch "only problems" beside the filter by domain that exists | 3.9 |
| SYS-04 | Long lists of pages in narrow cells | real | S4 | One line, the rest on a click | 3.9 |

## Appendix B. What changed

**After r3.1, on 23-12-26, because of Step V** (approved the same day): the page `/research/direction` stands in the table of questions and gets the budget file
`web/e2e/budgets/research-direction.json`; the new instrument on Home is built by Step V phase V-2, which closes HOM-04 and the instrument's part of HOM-03. V-2 needs the early part
of this step. If Step V's core is not built when Q-3 reaches Home, those two points are done here as written before.

**From r3 to r3.1**, the approved version:

| r3 said | Now |
|---|---|
| Seven open questions | All answered with A. D-51 approved. The early part comes before Step 3 |
| The library shows a key, so the test uses a made-up one | A fact and a defect of their own (F32, QD-26), and changes for Steps 10 and 11 (section (k)). New beside it: what the filter for the key must survive (F37, QD-31) |
| Story 2 gives the machine an address, and does not begin late in an hour | A closed network of its own. It waits for the full hour. The moment of decision is worked out last |
| Every click as a hand makes it | `humanClick` where the pointer matters. All clicks only in the deep set |
| Eight parts, each with test data of its own | The test data is made once and handed on |
| One file for all budgets and one for the inventory | One file per page, and a rule for a page that is taken back |
| A new database connection after 200 reads | The same, with the rules for the change, and tried under load |
| New files at 0 for both hook rules | An exception with its reason for one of them |
| `/onchain` has no room to spare at 1440 px | 61 px. The other number included a line that the budget leaves out |
| 242 browser tests | 242 definitions, which make 394 tests |
| What PR 355 repairs is listed as open | It is on `main` |

**From r2 to r3:**

| r2 said | Then |
|---|---|
| The order program gets a false clock (`faketime`) | The part of story 2 with several programs runs on the real clock |
| Two programs have the address of the exchange fixed in their code, and a wrapper changes it | Step 10 takes two addresses for tests, and the account archive takes its web client from outside |
| A small program of the test gives the order program its sources and signs of life | The site's real API serves the feed |
| Step O switches its mode to "enforce" | The owner does, with a PR |
| 45 PRs, 17 of them for pages | 32, of which 7 for pages, with one commit per page |
| Four pages miss the budget in the trial | None does. The trial of r2 also did not notice that some rows were cut off; the new one looks for that |
| Memory of a page: at most 10 more in both steps of 30 rounds | At most 5 more in 50 rounds, counted after a rest |
| `ty` on trial | Not used |
| The names of all numbers in one PR | Page by page |

New in r3: story 3 and the ninth hand-over of story 2; the shared allowance for language models; three rules for controls; the table of what
stands above the data on each page; what happens when the order program itself has a bug; the list of borders; four more rows in the table
of approved places; the facts F32 to F36 and the defects QD-24 to QD-30. What changed between r1 and r2 stands in r2.

## Sources

- The owner's research, "Post-Upgrade UI, Testing, and Fixing.md". The owner's audit of the live site, 22-12-26.
- Variant 1 (outside agent) and variant 2 (r1), both of 22-12-26, one critical reading of each, three of the merged text r2, and the outside
  reviews of r2 and r3, both of 23-12-26.
- The repository at `4c576136`; for what changed since then, at `f6bd9a94` (PRs 354, 355 and 356). The upgrade's spec set: revision 6, and
  the documents that changed on 23-12-26 (specs tree `97e53c88`). The Pair Trading and Timeline specs of 10 and 12-12-26.
- The exchange library as installed: nautilus_trader 1.231.0 (`scripts/exec/` in the evidence).
- One target per round: RubSE, https://arxiv.org/abs/2608.24138
- Review with evidence: https://arxiv.org/pdf/2608.18167
- Layout and eye tracking: https://pmc.ncbi.nlm.nih.gov/articles/PMC11435723/
- Schemathesis: https://schemathesis.readthedocs.io/en/stable/guides/python-apps/
- mutmut: https://mutmut.readthedocs.io/en/latest/
- Reference pictures: https://playwright.dev/docs/test-snapshots. They must be made in the environment that checks them, so CI makes them
- Cost of CI: https://docs.github.com/en/billing/concepts/product-billing/github-actions
- GitHub's machines, their size and their `sudo`: https://docs.github.com/actions/reference/github-hosted-runners-reference. A normal user
  may not make a closed network there: https://github.com/actions/runner-images/issues/10443
