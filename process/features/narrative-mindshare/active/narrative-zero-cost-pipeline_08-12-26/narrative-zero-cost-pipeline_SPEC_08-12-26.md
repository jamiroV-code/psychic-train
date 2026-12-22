# Zero-cost narrative pipeline (attention v4): Program SPEC (v2)

- Feature: narrative-mindshare
- Task folder: `process/features/narrative-mindshare/active/narrative-zero-cost-pipeline_08-12-26/`
- Phase: SPEC, program-level (umbrella) SPEC for a phase program. Requirements only; no approach chosen, no code.
- Date: 08-12-26. **Version 2.2** (09-12-26): records the owner's answers to all 17 questions and the owner's quality guardrails; status READY (what changed: B16). Version 2.1 (evening of 08-12-26) folded in slice C of the owner's follow-up directive (B17); version 2 replaced version 1 of the same day.
- Status: **READY** (09-12-26). The owner answered all 17 questions (Q1 to Q15 with Q3b and Q3c, every one option A) in the owner-decisions file of 09-12-26, accepted the follow-up research corrections CX-1 to CX-12 and added quality guardrails. All of it is in Owner Decisions, and Open Questions is "None". INNOVATE for P0 starts after slice B is merged (the owner's order), with the workflow strategy, pausing at each phase's VALIDATE and owner gate.
- Inputs: owner intent (08-12-26, verbatim in B15); the owner-supplied blueprint "Architectuur- en Onderzoeksblauwdruk voor een Strikt $0/Maand ... Pijplijn in justowling"; RESEARCH v2 `narrative-zero-cost-pipeline_RESEARCH_08-12-26.md` (same folder), checked against the live checkout read-only; the decision register D-1 to D-38; for v2.1, the owner's follow-up directive (08-12-26, 21:12 UTC) and its RESEARCH `narrative-onboarding-followup_RESEARCH_08-12-26.md` (same folder), whose slices A and B have their own SPECs (`narrative-onboarding-followup_SPEC-A_08-12-26.md`, `narrative-onboarding-followup_SPEC-B_08-12-26.md`) and whose slice C is this program.
- Skills used: vc-intent-clarify, vc-context-discovery, vc-plan-discovery, vc-scout, vc-test-coverage-plan (RESEARCH R10: Test Gap Analysis, Infra Improvement Suggestions, scenarios by strategy), vc-risk-evidence-pack (RESEARCH R11), vc-generate-spec (spec contract and program template), vc-agent-strategy-compare (Phase-End Recommendation Gate).

Layout note: the first sections are for the owner, in plain language. Everything engineer-facing (functional requirements, data shapes, validation rules, formulas, the source table, budgets, failure modes, test grounding, the traceability matrix) is in `## Background / Research Findings` (B1 to B17). Ids in square brackets point into RESEARCH: R1.x current system, BC claims, S source sheets, G gaps, F formulas, V golden vectors, T, H and A test scenarios, I test infrastructure, K risks, P owner probes. B13 links every finding to its requirement, criterion and scenario.

---

## Summary

The Narrative page's Discovery signal was built around X and Reddit, and both are switched off. Today at most 55 of its 90 weight points can produce data, and Google Trends is the only early source left, so a coin is flagged only when its Trends line rises, and the nine coins still waiting for an approved Trends keyword can never be flagged [R1.4]. Reddit's public access closes in March 2027 [BC-02]. This program adds free sources that tend to move first (developer commits, governance forums, DEX and perp activity, curated Telegram channels, research media, Farcaster), counts independent voices instead of message volume, scores the blueprint's new weighting (v4) next to the live one until the new sources have enough history, rebuilds narrative mindshare from the coins themselves, and adds a calibration that tests on the site's own frozen records whether early sources really lead, then suggests weights that only the owner can apply. Everything stays at $0 a month, runs on the owner's PC and never collects on GitHub. The shadow period is not a formality: on the first day under v4 no coin could reach the coverage floor (at most 27 of the required 30 points) [V-17], so v4 earns its data before the owner switches.

## User Stories / Jobs To Be Done

1. **US-1 Coverage:** As the owner, I want every coin in my universe to get a daily reading from several free sources, so a quiet mid-cap is measured as carefully as Bitcoin and nothing drops out because a quota ran out.
2. **US-2 Resilience:** As the owner, I want the signal to keep working with X off and after Reddit closes in March 2027, so the Narrative page does not lose most of its inputs again.
3. **US-3 Early sources first:** As the owner, I want sources that usually move early to carry most of the weight and late search and retail sources to count less, so I see a narrative forming before the crowd does.
4. **US-4 Voices, not volume:** As the owner, I want a coin's attention to count distinct people and channels, discounted when a few accounts dominate, and a coin with too few independent voices to be marked as such, so a bot raid or one loud channel cannot make a coin look like it is rising.
5. **US-5 Fair to every coin:** As the owner, I want a coin that simply has no perp market, DEX token or code repository to be marked "not applicable" rather than missing or zero, so it is neither punished nor flattered.
6. **US-6 Honest numbers:** As the owner, I want today's numbers to stay exactly as they are until I switch, rolling 24-hour numbers never to pretend to be calendar days, and plain numbers instead of labels, so I can trust what I read.
7. **US-7 Shadow, then my switch:** As the owner, I want to watch v4 next to v3 with a readiness report and switch myself, so the new weighting goes live only when it has the data to work.
8. **US-8 Mindshare from coins:** As the owner, I want narrative mindshare built from the coins I track, fair to coins in several narratives and to small caps, and stable when coins join or leave, so a narrative's share moves only when its coins' attention moves.
9. **US-9 Context as numbers:** As the owner, I want to see how many independent source groups are rising, how early sources compare with late ones, and how much a coin already ran up against BTC, as numbers, so I can judge for myself.
10. **US-10 Calibration I control:** As the owner, I want the site to test on its own records whether early sources really lead, and to suggest weights only when the evidence passes strict checks, so weights improve without anything changing behind my back.
11. **US-11 Within limits and on time:** As the owner, I want no free quota ever exceeded and the morning collection finished before the 08:00 digest, so nothing gets banned and the digest reports a complete day.
12. **US-12 One view of source health:** As the owner, I want one panel that shows each source's state, quota use, coverage and switch, and sources that end to end cleanly, so I know what the signal is built on today.
13. **US-13 Safe by default:** As the owner, I want no secrets in files or logs, no stored message text or author names, and every new source off until I have read its terms and switched it on, so the site stays safe and within the rules.
14. **US-14 Room to grow:** As the owner, I want the pipeline designed and tested for 300 coins while running at today's size, so growing the universe later is a setting, not a rebuild.

## What The User Wants (Behavioral Outcomes)

**What stays the same**
- Until the owner switches, the Discovery tab shows the same numbers, flags and history as today for the same data, and every frozen day stays as it was [T-01].
- Google Trends keeps one approved keyword per coin; nothing is batched with an anchor term [BC-06].
- Reddit and X stay off unless the owner decides otherwise; the /perp section, its cache and its wording are untouched [D-33, D-36].

**New sources and readings**
- Up to eight sources join the signal: Telegram channels, DEX activity, perp open interest, news and governance forums, GitHub developer activity (an existing slot, weighted 0 today), YouTube channels, TikTok (rotated) and Farcaster channels; Reddit only if the owner chooses (Q6) [S-01 to S-12].
- For channel and community sources, a coin's daily reading is the number of distinct voices that mentioned it, reduced when its three most active voices write most of the mentions; three or fewer voices read 0 [F-2].
- A coin below a source's breadth floor (8 voices for Telegram and Farcaster, 3 for YouTube, news and TikTok, 50 DEX transactions a day) shows its change marked "low breadth", and that source does not count toward its coverage or rising weight [F-3].
- A coin with no perp market, DEX token, repository or protocol shows "not applicable" for that source; it is not missing and not zero [S-02, S-03, S-05, S-06].
- A coin shows "young" for a new source until that source has enough history, with the date it will start to count [G-03].
- Rolling 24-hour numbers (DEX, Hyperliquid) show the time their window ends; a day without a snapshot at the usual spacing is missing, never moved to another day [G-10].
- Funding, taker ratio, long/short ratio, buy share, DEX share and views appear as facts next to the coin and never move its score [S-02, S-03].

**Shadow and switch**
- Every day the page can show what v4 would have scored next to the live v3 result, clearly marked as not live [R9.7].
- A readiness report shows, per coin type, how much v4 weight each coin can already cover and what share of coins can reach the floor of 30; on the first day it reads 27, 19 and 14 points and 0% [V-17].
- When the owner switches, history keeps each day's own weights, so past days never change [R1.3].

**Mindshare and context**
- A Mindshare view shows each narrative's share of attention two ways: fractional (a coin in several narratives splits its attention) and capital-neutral (big coins cannot drown small ones), with day-to-day change measured only over coins present on both days [F-6 to F-8].
- Each coin and narrative shows: how many independent source groups are rising (a plain count), the share of its coins with usable data, early versus late attention growth as one number, and its prior 7-day return against BTC with the numeric range it falls in; no named labels [F-9 to F-11, G-45].

**Calibration**
- On the reminder dates (18-01-27 diagnostics, 18-04-27 suggestions) and on demand, a read-only table shows for each horizon: source, current weight, suggested weight, change, and whether each check passed [R9.8].
- Where there is not yet enough clean history, the table says "diagnostics only" instead of suggesting anything; on 18-04-27 that is the result for every horizon except 3 days [V-15].
- The owner gets one Telegram note per report through the existing notifier, held during quiet hours; nothing is applied until the owner approves a new weights version [D-24].

**Health and limits**
- The sources panel lists every configured source, parked ones included, with its state, requests used against each limit, coverage and switch; every new source starts switched off [T-24].
- A source that runs out of quota pauses until its limit resets and says so; a source that is banned for the day stops for the day; one slow source never delays the rest [R8].
- When Reddit or any other source ends, it shows "ended" and its weight leaves the coverage so the rest rescales; frozen days stay as they were [BC-02].
- The morning collection completes before the 08:00 Brussels digest, and the day's frozen record states the newest date it used for every source [G-44].

**Safety**
- No key appears in files, commits, logs or the page; message text and author names are never stored; voices are kept only as salted hashes [K-12].
- A source cannot be switched on before the owner's terms decision for it is recorded [A-02].

## Flow / State Diagram

### Daily pipeline (ASCII, Brussels time; CET is UTC+1 in winter)

```
00:00 UTC (01:00 CET)  UTC day D-1 closes; Monid's daily allowance resets
        |
        v
[night slots (Q12 A)]
  supervisor-run collectors for D-1, each inside its own request ledger:
  Monid (any 60 min <= 45, day <= 200) | YouTube | Farcaster | GitHub
  keyless sources may also run here: Telegram preview | DEX | perp OI | news and forums
        |        (PC off at night? the slots run after boot; late data counts the next day)
        v
07:40  morning launcher (one run, IgnoreNew):
  existing steps: Wikipedia, CoinGecko, universe, ledger | categories | exchange volume |
                  Hyperliquid volume | Trends | onboarding resolvers | (Reddit, X: owner switch)
  any new sources placed in the launcher, each with its own time budget
        |
        +--> a source over its time budget --> reported "partial", the others continue
        v
  freeze: today's live record (v3) and shadow records (v4, later calibration profiles),
          per window 7 / 30 / 90, first write wins, newest date per source   [Q15]
        |
        v
  verify --> record probes for the sources that passed
        |
        v
08:00  Brussels digest (Telegram), held 23:00 to 07:00
        |
        v
 page reads the stores live; Discovery, sources panel, Mindshare, calibration read-out
```

### Coin and source state (Mermaid)

```mermaid
stateDiagram-v2
    [*] --> NotApplicable: no perp market / DEX token / repo / protocol
    [*] --> SwitchedOff: source switch off (default for new sources)
    SwitchedOff --> NotProbed: owner switches on after the terms decision
    NotProbed --> Young: probe recorded, history below the gate
    Young --> Measured: history gate passed (Q4)
    Measured --> Ok: breadth floor met
    Measured --> LowBreadth: below the floor (shown, does not count)
    Ok --> Rising: change at or above the source's threshold
    Rising --> Ok: change below the threshold
    Ok --> Missing: no value for the day (outage, PC off, spacing missed)
    Missing --> Ok: value returns (no zero filled in)
    Ok --> Partial: coverage incomplete or time budget ran out
    Partial --> Ok
    Ok --> Paused: quota spent (until the limit resets) or banned for the UTC day
    Paused --> Ok
    Ok --> Ended: source end date reached (weight rescales away)
    Ended --> [*]
```

Only Ok and Rising add to covered weight; only Rising adds to rising weight. Not applicable, low breadth, young, missing, partial, paused, switched off and ended add nothing and are never read as zero.

### Weights lifecycle (Mermaid)

```mermaid
flowchart LR
    V3[v3 live] --> SH[v4 scored in shadow every day]
    SH --> RR[readiness report]
    RR -->|owner decides, Q3| SW[owner merges v4: v3 moves to history with its last day]
    SW --> V4[v4 live; shadow profiles keep running]
    V4 --> CAL[calibration on reminder dates and on demand]
    CAL -->|gates fail or data short| DIAG[diagnostics only]
    CAL -->|all gates pass| SUG[suggestion table + one Telegram note]
    SUG -->|owner approves, Q13| V5[new version via the same history rule]
    SUG -->|owner declines| V4
```

### Calibration checks (ASCII)

```
frozen records + daily close archive
        |
        v
clean coin-days only: frozen that day, evidence for every input, nothing filled in later,
membership as of that day, horizon matured, close present          (else: excluded, counted)
        |
        v
{T_eff >= 26 at this horizon?} --no--> "diagnostics only" (coverage, breadth-blocked share, lags)
        | yes
        v
purged walk-forward folds, embargo >= 7 days, statistics fitted inside each training fold
        |
        v
gates: 1 data   2 deflated Sharpe > 0.95 and BH q < 0.05 (all trials counted)
       3 bootstrap lower bound of out-of-sample IC > 0, change <= 5 points per quarter
       4 PBO < 0.25   5 after-cost spread > 0 (numbers only)
        |
        +--any gate fails--> "no suggestion" + reasons
        v
suggestion (weights in [0, 35%], sum 1, shrunk toward the owner's prior)
        |
        v
every trial appended to the register --> read-out table --> one Telegram note --> owner
```

## Acceptance Criteria (Testable Outcomes)

Every criterion is proven by automated tests that fake every provider and Telegram; no automated test reaches a provider (a standing repo rule). Scenario names come from RESEARCH R10 (grounded in the existing test files listed there); B11 maps them to those files.

- **AC-1 Parity:** With the program installed and v3 still live, every committed frozen day re-scores identically and the Discovery tab shows the same numbers, flags and history as before for the same data. New settings default to today's behaviour for the existing sources: no smoothing, a 10% rising threshold, no breadth floor, today's history gate.
  proven by: `v3-parity-replay` (T-01: committed frozen records re-scored byte for byte; new keys absent equals v3)
  strategy: Fully-Automated
- **AC-2 Effective attention:** For a channel or community source, a coin-day counts distinct voices, discounted by the share of mentions written by its three most active voices (measured before any per-author cap); three or fewer voices read 0 as a measured value. The change uses that source's smoothing, so the reference cases read: breakout +168.6%, quiet coin +4.0%, bot raid -47.2%, and 0.5 to 2.0 messages +27.3% instead of +300%.
  proven by: `effective-attention-golden` (T-02: V-01 to V-04, V-07; concentration before the cap; 3-voice boundary)
  strategy: Fully-Automated
- **AC-3 Breadth floor and not applicable:** Below a source's floor (8 voices for Telegram and Farcaster, and for Reddit if built; 3 for YouTube, news and TikTok; 50 transactions a day for DEX, counting only pools above the liquidity floor) the change is shown as "low breadth" and adds nothing to covered or rising weight. A coin with no perp market, DEX token, repository or protocol reads "not applicable", which is neither missing nor zero and never lowers its coverage share. The rising threshold is per source, with the values the owner sets (Q5).
  proven by: `breadth-floor-boundaries` (T-03: 7 versus 8, 2 versus 3, 49 versus 50), `not-applicable-is-not-missing` (T-04)
  strategy: Fully-Automated
- **AC-4 Honest zeros and rolling numbers:** A 0 appears only when every listed channel or feed was read back past the start of that UTC day, the day's check read returned data, and the coin's usual level is under 5; otherwise the day is missing. A rolling 24-hour number shows the time its window ends, is never presented as a closed calendar day, and counts only when it lies a whole number of days, within the set tolerance, after the previous counted point; otherwise the day is missing, never shifted. Amendment A-P1b-1 (15-12-26, owner catch 4 of the INNOVATE-P1 review and owner decision 1 of the PLAN-P1b review). (a) Coverage: the rule 'every listed channel or feed' becomes 'at least 90 percent of the effective listed channels or feeds (integer rule: reached x 10 >= listed_effective x 9; entries with an open removal card leave the denominator; with more than 20 percent of the list suspended, or a start after 06:30 UTC of the next day, nothing is written), a pass canary returned data, and the coin's trailing 28-day median is under 5 or the coin has no stored value in those 28 days'; below that, or with an unreadable store, the day or the coin is missing, never 0; a missing day is not backfilled and is a gap in the history gate; per-channel coverage is recorded in the day's completeness document and its counts in each coin-day evidence row. (b) Voice independence: every Telegram voice has a kind from {news-wire, research, onchain, trader, defi, memecoin, airdrop, ecosystem-community, asia-desk, aggregator}; official project channels and exchange channels are refused; at most 5 news-wire channels; news entries are independent outlets or governance forums.
  proven by: `voice-zero-rule` (T-05), `rolling-window-spacing` (T-06: on time, late, early, a skipped day, no clock-hour logic)
  strategy: Fully-Automated
- **AC-5 Matching precision:** On a labelled test set of messages that use coin names as ordinary words, including the 23 coins the site already treats as ambiguous names, no message is linked to a coin wrongly. Coins still in their watching period are matched but not scored. Message text is not kept after matching. On the owner's PC, 10,000 messages are matched against about 270 coins in at most 2 seconds.
  proven by: `matcher-precision-fixture` (T-07, Fully-Automated), `matcher-benchmark` (H-02, Hybrid: timing on the owner PC)
  strategy: Hybrid
- **AC-6 Free limits never exceeded:** Counting every request, retries and empty answers included: Monid stays at or under 45 requests in any 60 minutes and 200 per UTC day across Reddit, TikTok and YouTube; Binance futures data at or under 1,000 requests in any 5 minutes; Hyperliquid at or under 1,200 weight a minute; GitHub inside its hourly points; YouTube under 10,000 units a day without ever using its search call; Telegram at most 1 request every 2 seconds. A 418 or 429 answer stops that source until the next UTC day. Google Trends keeps one request per coin and rotates only beyond about 150 coins. A simulation at 100, 150, 200 and 300 coins stays under every limit and reports each rotated source's cycle; at today's universe size every rotated coin is visited at least every 3 days.
  proven by: `request-ledgers` (T-08: fake clock, a late slot, retries, 418 and 429), `quota-simulation` (T-09: N = 100 / 150 / 200 / 300 against the R8.1 table)
  strategy: Fully-Automated
- **AC-7 History and evidence:** A new source counts in live scoring only after its history gate (the rule the owner picks in Q4) and shows "young" with the date it will count until then. Values filled in after the fact are flagged; they never enter the point-in-time history or calibration. Calibration refuses any series that lacks its evidence records.
  proven by: `history-gate-and-evidence` (T-10: gate boundary per window, backfilled flag, a series without evidence rows)
  strategy: Fully-Automated
- **AC-8 Shadow and readiness:** v4 is scored every day next to the live version, under its own name, frozen per day and window with first write wins, and is never shown as the live result. A readiness report shows per coin type the v4 weight a coin can cover and the share of coins able to reach the floor of 30; with only today's sources it reads 27, 19 and 14 points and 0%, and it rises as each new source passes its gate.
  proven by: `shadow-freeze` (T-12), `readiness-report-golden` (T-13: V-17 values and dated source starts)
  strategy: Fully-Automated
- **AC-9 Safe settings and a clean switch:** A weights setting with an unknown source, overlapping groups, an early source outside the seven early slots, a late source in the early set, or a smoothing, threshold or floor value out of range is refused with a reason. When the owner switches, the old version moves into the history with its last day, every chart day stays scored with its own version, and frozen days do not change.
  proven by: `v4-config-validation` (T-11: rejection table; shipped-version pin moved to v4 with v1 to v3 history), `version-per-day-history` (T-14)
  strategy: Fully-Automated
- **AC-10 Market and developer sources:** The perp reading is the sub-weighted mean of each venue's own open-interest change, rescaled over the venues with data and never the change of summed open interest: +20.00% for Binance +30% and Hyperliquid +10% at 50/50, +30.00% with Hyperliquid missing, and the summed reading of +26.67% never appears. DEX activity is the day's transactions over the coin's pools above the liquidity floor. Developer activity counts distinct human committers over 28 days, without bots, forks or data-only repositories. DefiLlama stays daily fees, not total value locked. The spot slot follows the owner's choice on Hyperliquid (Q3b), and only from v4 on.
  proven by: `market-slots-golden` (T-15: V-19, pool floor, bot and fork exclusion, spot slot with and without Hyperliquid)
  strategy: Fully-Automated
- **AC-11 Context stays context:** Funding, taker ratio, long/short ratio, buy share, DEX share and views never change a score, covered weight, rising weight or flag. Each coin and narrative also shows: the count of independent source groups rising out of those with data (a group counts once), the share of coins with usable data, early versus late growth as one number (+40% early against +5% late reads +0.2877; against +0.1% it reads +0.3355, not 400), and the prior 7-day return against BTC with its numeric range (up to +5%, +5% to +20%, above +20%). No label, badge or ranking is built from them.
  proven by: `context-facts-inert` (T-16: facts changed, scores identical), `context-metrics-golden` (T-17: V-09, group counted once, ranges as numbers)
  strategy: Fully-Automated
- **AC-12 Mindshare v2:** Each narrative's share is shown fractional and capital-neutral, built from the coins and the sources the owner picks (Q1, Q14), with change measured over coins present on both days. Reference values: fractional 78.57 / 16.67 / 4.76; capital-neutral 41.47 / 33.63 / 24.90; a coin joining a narrative gives a matched change of 0.00% where the naive change reads +7.01%. Shares sum to 100%. A narrative with fewer than 3 coins with usable data reads "low data". Each narrative also shows the winsorised mean (95th percentile) and the median of its coins' values.
  proven by: `mindshare-v2-golden` (T-18: V-08, V-10, sum within 0.01, low-data boundary)
  strategy: Fully-Automated
- **AC-13 Calibration uses only clean history:** Calibration uses only coin-days that were frozen that day, have an evidence record for every input and nothing filled in later, use the membership of that day, have a matured horizon and a stored closing price; a missing close gives a missing outcome, never 0. A test feature equal to the future outcome is refused, statistics are fitted inside each training fold only, every test fold is followed by an embargo of at least 7 days, and every trial ever run, failures included, is in an append-only register whose chain shows any edit or deletion.
  proven by: `price-archive` (T-19), `leakage-canary` (T-20), `trial-register` (T-21: edit, deletion and torn-tail cases)
  strategy: Fully-Automated
- **AC-14 Strict calibration checks:** A suggestion appears only when every check passes: at least 26 effective independent periods at that horizon (otherwise "diagnostics only"); deflated Sharpe above 0.95 and Benjamini-Hochberg q below 0.05 counting every trial in the register (at least the 24-cell grid); out-of-sample bootstrap lower bound above 0; probability of overfitting below 0.25; weights between 0 and 35% summing to 1, moving at most 5 points per quarter and shrunk toward the owner's prior. Test data made of pure noise never produces a suggestion; test data with a planted lead does.
  proven by: `calibration-gates-synthetic` (T-22: null world, planted world, short-data world, caps and shrinkage table V-13)
  strategy: Fully-Automated
- **AC-15 Nothing applied automatically:** Calibration never changes a live weight. Its result reaches the owner as a read-only table on /narrative (source, current weight, suggestion, change, check results, trial count, date range) and as exactly one Telegram note per report through the existing notifier, held during quiet hours. A weight changes only through a new weights version the owner approves (Q13; under the v2.1 recommendation, from the diff table in Telegram).
  proven by: `no-auto-apply` (T-23: live settings unchanged after a passing run; one note; quiet-hours hold), `calibration-readout-review` (A-03: owner reads the first table)
  strategy: Fully-Automated
- **AC-16 Source health and clean endings:** The sources panel lists every configured source, parked ones included, with its state (ok, young, low breadth, not applicable, missing, partial, paused, switched off, ended), requests used against each limit, coverage of the universe and the switch; every new source starts switched off. When a source passes its end date, it reads "ended", its weight leaves the coverage so the rest rescales, and frozen days stay as they were.
  proven by: `sources-panel-states` (T-24: a row per configured source, each state, quota against limit), `source-ended` (T-27), `first-week-health` (H-04: 7 real days per source)
  strategy: Fully-Automated
- **AC-17 Platform rules hold:** Every existing guard passes with the new parts and no frozen exception list grows: verdict words stay out of the narrative package; Telegram's API host stays in the notifier; Reddit code contains no archive search; pure collector code reads no hour of the day; one honest User-Agent identifies every request; new routes sit in the router contract with chart health; responses only add fields; new charts are on the chart guard list. The pins that must move (shipped weights version, launcher source sets, chart list) move in the change that needs them.
  proven by: `guards-hold` (T-25: all 16 guards plus their planted negatives), `payload-additive` (T-28)
  strategy: Fully-Automated
- **AC-18 Secrets, privacy and terms:** No key appears in files, commits, logs, responses or test output; keys live in the PC's encrypted key files and load only for the step that needs them. Voices are stored only as salted hashes under a neutral name and message text is never kept after matching. No automated test reaches a provider. A source cannot be switched on before its terms decision is recorded.
  proven by: `secrets-and-privacy` (T-26), `key-setup` (H-05: key setters and loader on the owner PC), `terms-review-record` (A-02: the owner's decision per source)
  strategy: Hybrid
- **AC-19 On time, frozen after collection:** Each source has its own time budget; a source that runs out is reported "partial" and never delays the others. Measured on the owner's PC, the morning collection finishes before the 08:00 Brussels digest. The day's frozen records are taken after the last collection step and state the newest date used for each source; a source that arrives later counts the next day.
  proven by: `runtime-budget-simulation` (T-31), `freeze-after-collection` (T-32), `morning-pass-timing` (H-03: one real morning on the PC)
  strategy: Hybrid
- **AC-20 Readable on every screen:** Every new state, number and view (sources panel, context columns, Mindshare, calibration read-out) shows values from the API with units, never computes them in the page, uses no named buckets, and adds no horizontal scroll at 375, 768 or 1280 px (the two accepted 375 px cases stay the only ones). The sources summary counts the live version's weighted sources and weight, in the same form as today ("Sources: N of M live, X of 100 weight").
  proven by: `ui-components` (T-29), `e2e-narrative-states` (T-30: routed and seeded states at three widths), `live-narrative-page` (A-01: real data after the first shadow day)
  strategy: Fully-Automated

## In Scope (source changes for EXECUTE)

Listed so the owner sees what each phase changes; PLAN confirms the exact files. Each phase runs the full inner loop (R, I, P, PVL, E, EVL, UP) with an independent review before merge (D-26). Phases are ordered so the sources that need the longest history start collecting first: every week a source starts later moves its gate dates a week later [V-18].

**P0 Foundation (no new source yet; v3 numbers unchanged)**
- Scoring engine and Discovery config: per-source smoothing, rising threshold, breadth floor and history gate as versioned settings with today's values as defaults; the not-applicable state; a second group (video); validation that the early set holds only phase 1 to 3 slots [FR-1 to FR-7; G-06, G-07].
- Coin matcher and effective-attention rules as pure functions with the precision corpus [FR-2, FR-16; BC-16, K-05].
- Request ledger for "any 60 minutes", "any 5 minutes" and the UTC day, separate from the supervisor's tumbling budgets [FR-13; G-12, G-43].
- Evidence required for every new store; calibration refuses series without it [FR-10; G-15].
- Spacing rule for rolling numbers [FR-12; G-10, G-37].
- Freeze timing (Q15) and the newest date per source in each frozen record [FR-15; G-44].
- Daily close archive for scored coins and BTC [FR-21; G-16].
- Baseline record of the test suites before the first change, per file [G-42].

**P1 Keyless sources (start as early as possible)**
- Telegram channels through the public web preview, news and governance forums (RSS, newsletters, Discourse, Hacker News), DEX activity, perp open interest (Binance, Hyperliquid), DefiLlama extras [S-01, S-02, S-03, S-05, S-07].
- Their dataset entries, switches (off), probe records, sources panel rows, map files (coin to contract, coin to perp market) and curated lists (Q10) [FR-17, FR-18].
- Hyperliquid volume out of the spot slot (Q3b A; effective from v4 only) [BC-22].
- Binance archive reader extended beyond BTC and ETH for attention backfill, writing only to the attention store [G-30, G-11].

**P2 Keyed sources**
- GitHub developer activity (read-only token), YouTube channels, Farcaster (only if probe P-07 passes), TikTok through Monid; no Reddit in v4 (Q6 A) [S-06, S-08, S-10, S-11, S-12].
- Key setter and loader for the stream keys and the slots for Monid (Q12) [FR-33; G-35].

**P3 Weights v4 in shadow, context and the sources panel**
- v4 config with v1 to v3 history; shadow records; readiness report [FR-8, FR-9; G-02].
- Context facts and context metrics on Discovery [FR-23, FR-24].
- Sources panel for 15 sources and the new states; UI for every new state [FR-32].

**P4 Mindshare v2**
- Fractional, capital-neutral and matched-cohort views over the narratives and sources the owner picks (Q1, Q14), shown where the owner picks (Q2) [FR-22].

**P5 Calibration**
- Clean-day selection, labels, folds and leakage canary, trial register, checks 1 to 5, read-out table, one Telegram note [FR-26 to FR-30]. First run: diagnostics for the 18-01-27 reminder.

**Owner actions, not phases**
- Recording a terms decision and switching each source on (A-02).
- Switching v3 to v4 (Q3), and approving any later suggestion as a new version (Q13).

**Tests and docs in every phase**: the scenarios named in each criterion; pins that must move (shipped weights version, launcher source sets, chart guard list); the deploy README, data-source catalog, architecture context and decision register (a new decision entry for v4 and for each owner answer).

## Out Of Scope

- X as a source: no free tier, and the blueprint itself parks it at weight 0 [BC-01]. It stays readable for older weight versions.
- Telegram's Bot API or any logged-in Telegram client; only the public web preview [G-22].
- Arctic Shift or any other Reddit archive (the owner declined archives in D-32; a guard enforces it) [BC-04, G-38].
- GDELT and Bluesky (optional in the blueprint; off) and the sources the blueprint itself rules out: CryptoCompare Free, CryptoPanic API, Stocktwits, Santiment, Discord [BC-34].
- Any paid plan, trial or bought account; any collection on GitHub [D-32, D-36].
- Batching Google Trends with an anchor term [BC-06].
- Weight changes made by the software; any trading signal, stance word, confidence badge, agreement score or narrative state label [D-2, D-24].
- Any change to /perp, its cache, its collector or its wording [D-33].
- Storing message text, author names or profile data.
- Separate Windows tasks per collection slot [BC-26, G-13].
- New narratives or narrative membership changes (owner edits, as today) [D-25].
- A public or multi-user deployment.

## Constraints

- **$0 a month**, free tiers only, inside each provider's terms; every new source is off until the owner records a terms decision [BC-03, P-09].
- **Read-only on the live checkout**: agents never edit, pull, build or restart it; work happens in worktrees and reaches the PC through the normal sync (D-37).
- **No collection on GitHub**: `ci.yml` only, no schedule, no commits (D-36). Live provider calls from tests are forbidden; every new test module denies the network [R1.10].
- **No secrets** in files, commits, prompts or logs; keys in the PC's DPAPI key files, loaded only around the step that needs them; attention keys load only in the attention launcher, except the stream keys (Monid, YouTube, Neynar, GitHub), which live in their own DPAPI key file loaded by the API launcher for the supervisor's night slots (Q12 A); the deploy-shape guard is extended on purpose [R1.6, G-35].
- **Show data, not verdicts** (D-2): no "triggered" or "confirmed" in the narrative package; no signal-agreement view, confidence badge, trend tag or narrative state label; counts and numbers only [G-24, G-45].
- **Owner sets weights** (D-22, D-24): nothing applied automatically; every version change keeps the old version in history with its last day (T150 guard) [R1.3].
- **Existing contracts**: first write wins for stores and frozen records; evidence before value; the zero rule; `fallback_coverage_only` stays; volumes and open interest are never summed across venues [R1.1, R1.2].
- **Guards** (all 16 in R1.10), including: no raw atomic writes outside the cache module; new files use `cache.cache_root()`; no new database connections outside their allowlists; plain-English dataset metadata without banned words; no hour-of-day logic in pure collector modules; one honest User-Agent; no archive search in Reddit modules; no `author` or `username` keys in stored rows.
- **Time**: the morning launcher starts at 07:40 and the digest goes out at 08:00 Brussels; quiet hours 23:00 to 07:00 [R1.6].
- **Rolling numbers** are never stored or shown as closed UTC days (AD-2 of the perp module) [G-10].
- **Scale**: designed and tested for 300 coins; runs at today's universe (top 100 plus members up to rank 120) [D-31].
- **Process**: full RIPER-5 lane per slice with independent review and EVL gates (D-26); risk tiers RT3 for scoring and RT4 for keys, deploy and new public responses [R1.11].
- **Web (P3 to P5)**: the owner's UI guardrail G-UI (Owner Decisions): Svelte 5 with LayerChart v2 per-layer imports, `.update(nextProps)` on every new island mount, UTC epoch-millisecond sync, `<ChartStatus />` on every new chart and every new chart file on the chart guard list.
- **Golden vectors and gates**: V-01 to V-20, GV-1 to GV-7, W-1 to W-7 and every pre-merge command stay intact (G-GV).

## Owner Decisions (standing, from the decision register, the 08-12-26 follow-up directive and the owner's answers of 09-12-26)

These are decided and bind this program. The owner's answers to the 17 open questions (09-12-26) and the owner's quality guardrails close the section.

- **D-2** Show data, not verdicts: no verdict flags, agreement views, confidence badges, trend tags or narrative state labels.
- **D-22** The Discovery signal is a weighted blend; weights are the owner's to change, never automatically. Since T130 weights need not sum to 100; since T204 (v3) the CoinGecko fallback counts for coverage only.
- **D-24** One frozen signal record per window per day, first write wins; calibration reminders on 18-01-27 (report) and 18-04-27 (weight suggestions); the owner decides every change.
- **D-25** Top 100 with reasoned exclusions; 11 narratives with multi-membership and a 3-coin minimum.
- **D-26** Full RIPER-5 for every new slice, with independent review and EVL gates.
- **D-30** One trustworthy Google Trends keyword per coin; 23 coins on the ambiguity list; approvals in the keyword file.
- **D-31** Coins join after 14 consecutive top-100 days and leave after 7 outside rank 120; new coins start in shadow. When slice B ships, its rolling probation replaces the entry rule (SPEC-B OD-B2); the exit rule stays at rank 120 for every member (SPEC-B OD-B11).
- **D-32** Reddit collection on the live identity route only; archives declined; every new switch defaults off; no live probe by agents.
- **D-33** Stance words only inside the PERP section.
- **D-36** No data collection on GitHub; Reddit and X stay off behind the collector switch.
- **D-37** The live checkout is never worked in.

**From the owner's follow-up directive (08-12-26):**
- **Mandate**: "All recurring human decisions happen exclusively inside the Telegram bot channel (`mysite-narrative-bot`). Outside one-time setup, there must be zero manual JSON edits, zero manual Git PRs to activate newly onboarded coins in /narrative or /pair-trading, and zero silent stuck states." Every recurring decision this program creates (curated list additions, weight versions, map entries) is therefore made in Telegram (Q10, Q13 and PL-11 notes).
- **Slices**: the follow-up runs as slice A (live fixes, RT2), slice B (zero-touch onboarding and Pair Trading activation, RT3) and slice C, which is this program (RT3/RT4). Slices A and B ship first.
- **Point-in-time universe record** starts in slice B (its OD-B9) and is this program's membership source for calibration, next to the frozen records.
- **Confirmed by the directive, already required here**: the v4 weights of B6; voices discounted by concentration with smoothing and breadth floors (FR-1 to FR-3); the fractional and capital-neutral Mindshare views with the matched cohort (FR-22); the context numbers (FR-24); the calibration method (FR-26 to FR-30); the 07:40 refresh and the 08:00 digest.
- **Calibration cadence**: a weekly offline run in addition to the D-24 reminder dates (PL-10).

**The owner's answers (09-12-26), every one option A:**
- **Q1 Narratives**: Mindshare v2 uses the 11 coin narratives Discovery uses; the 5 keyword narratives stay readable for older dates.
- **Q2 Place**: a fourth tab "Mindshare" on /narrative, next to My baskets, Discovery and New coins.
- **Q3 Start**: v4 runs in shadow next to v3 with the readiness report; the owner switches when ready.
- **Q3b Spot slot**: from v4, Hyperliquid volume leaves the spot slot and becomes a context fact next to perp open interest; the spot slot is Binance 50, Coinbase 31.25, Kraken 18.75. v3 history keeps its four venues.
- **Q3c Perp sub-weights**: Binance 50, Hyperliquid 50.
- **Q4 History gate**: from v4, a source counts in a window once it has 7 points plus the window's days (14 for the 7-day view, 37 for the 30-day view, 90 for the 90-day view); v3 keeps 90 everywhere.
- **Q5 Rising threshold**: 35% for Telegram, news, Farcaster, YouTube and TikTok; 10% for the existing and market sources.
- **Q6 Reddit**: skipped in v4 (weight 0, still readable for old versions). Arctic Shift stays out under D-32 and guard 12. Monid's 50 calls a day go to TikTok.
  - **Owner reversal 20-12-26: Q6 B.** Reddit is in v4 at weight 6 (total 100) through Monid's free Reddit tool (`reddit_monid`: 25 subreddits x 2 pages = 50 calls a day; TikTok keeps its 45; one Monid key, budget and owner switch `attention_tiktok_rotated`). Authors are hashed with the voice salt; breadth floor 8. Guard 12 has the narrow PL-13 exemption, and a test pins that the module reaches only api.monid.ai. Arctic Shift stays out.
- **Q7 Google Trends**: one approved keyword per coin (D-30); rotation over 2 days only beyond about 150 coins; never batched with an anchor.
- **Q8 Labels**: numbers and numeric ranges only, for example "+12% (+5% to +20%)"; no named buckets (D-2).
- **Q9 Calibration results**: a read-only table on /narrative plus one Telegram note per report, which is a diff table when weights are suggested.
- **Q10 Curated lists**: research drafts the first lists for the owner's approval; every later addition or removal is proposed and approved in Telegram.
- **Q11 Design size**: design and test for 300 coins; run at today's universe size.
- **Q12 Stream keys**: a separate encrypted (DPAPI) key file for Monid, YouTube, Neynar and GitHub, loaded by the API launcher for the supervisor's night slots; the deploy-shape guard is extended on purpose.
- **Q13 Weight versions**: the bot sends a diff table with [Approve] and [Reject]. Approve writes a new version into a versioned, append-only PC-local weights file under the approved root and moves the old version into `weights_history` with its last day. A committed repo version wins for the same version id; the frozen-record guard covers the file.
- **Q14 Mindshare sources**: the attention sources that compare across coins (the voice sources and Wikipedia pageviews); Trends, volume and open interest are left out; a 95th-percentile winsorized mean and the median per narrative are shown next to the shares.
- **Q15 Freeze timing**: v4 shadow records freeze after the last collection step; the live v3 record keeps today's timing until the switch, so the D-24 history stays consistent; every record lists the newest date used per source.
- **Research corrections**: the follow-up RESEARCH's corrections CX-1 to CX-12 are accepted.

**The owner's quality guardrails (09-12-26):**
- **G-UI No feature dilution in the slice C pages (P3 to P5).** Slices A and B change no web code. When P3 to P5 reach the /narrative pages, they keep the full workbench depth:
  - Svelte 5 with LayerChart v2 and per-layer imports (`layerchart/svg`, `layerchart/canvas`), never the root barrel.
  - Every new island mount in `web/lib/island-loader.ts` exposes `.update(nextProps)`, so a React state update never resets the user's zoom or pan.
  - Charts sync on UTC epoch milliseconds (`Date.getTime()`, `scaleUtc()`), not the older daily grid index, so the /narrative charts fit the coming site-wide Quant Mode and multi-cadence stacker.
  - Every new chart component mounts `<ChartStatus />`, and every new chart file is registered in `web/lib/__tests__/freshness-coverage-guard.test.ts`.
  - Mindshare v2 (fractional, capital-neutral, matched-cohort change, winsorized mean and median), the context numbers (early versus late log ratio, participation breadth, coverage ratio, prior 7-day BTC excess as a numeric range) and the read-only Calibration Explorer stay rich and visual, and strictly D-2.
  - Checked on main 8b406b9 (09-12-26): Svelte 5.57 and LayerChart 2.5.0 are already dependencies, and the locked LayerChart exports both subpaths (SVG-only and Canvas-only variants of Chart, Spline, Axis, Points, Area and Rule). Every existing island imports the root barrel, so the rule applies to new islands and leaves the existing ones alone. The loader's `update` is optional today (a handle without it is re-mounted); new handles must carry it. The shared panel store (`web/islands/panel-sync.svelte.js`) keeps its range as daily grid indices and feeds an end-to-end attribute, and the narrative panel uses a local-time scale, so PLAN decides how the epoch-millisecond sync sits next to them without changing the existing charts.
- **G-GV Golden vectors and pre-merge gates stay intact**: V-01 to V-20 (RESEARCH; B5 lists the ones the criteria cite), GV-1 to GV-7 in SPEC-B and W-1 to W-7 in SPEC-A, and every pre-merge pytest, guard, vitest, islands-build and type-check command, stay as written. PLAN may add tests; it may not remove or weaken one.
- **Order**: slice A, then slice B, then INNOVATE for P0 to P5 with the workflow strategy, pausing at each phase's VALIDATE and owner gate.

## Decisions Handed To PLAN

Engineering choices, not owner questions. PLAN decides each one, records the choice, and keeps the recommendation unless evidence says otherwise.

- **PL-1 Source ids.** `telegram_channels`, `dex_activity`, `perp_oi`, `news_gov`, `youtube_channels`, `tiktok_rotated`, `farcaster`; existing ids unchanged. `perp_positioning` is taken by the perp domain [G-11]. (v2.1: the directive's names `dexscreener_breadth`, `perp_positioning`, `defillama_fundamentals`, `github_dev_human`, `discourse_rss_hn`, `reddit_streams`, `trends_anchored`, `youtube_tiktok_retail`, `farcaster_builders` and `wikipedia_pageviews` are the same slots; they stay documentation aliases, and `perp_positioning` cannot be used.)
- **PL-2 Where each collector runs.** Keyless sources as supervisor datasets in the night, finishing before the freeze, or as launcher steps, chosen by measured runtime (R8.3, H-03); keyed sources run as supervisor night datasets with their own key file (Q12 A). The launcher source-set pin moves in the same change [G-36].
- **PL-3 Request ledger.** A ledger of sent requests separate from the supervisor's tumbling budgets, with an injected clock, counting retries and empty answers; one key per provider limit (Monid hour and day, Binance futures 5 minutes, Hyperliquid minute, GitHub hour) [G-12, G-43, I-02].
- **PL-4 Spacing tolerance** for rolling numbers: recommended 90 minutes; points outside it are kept as context only [G-10].
- **PL-5 Matcher.** Aliases from the existing Trends, Wikipedia and query files plus cashtags; D-30's ambiguous coins need a crypto context word; the precision corpus lives in the tests only [K-05].
- **PL-6 Telegram parser.** Uses a parser the API already depends on (check the dependency list; a new dependency is an RT4 change); never the scraping toolkit; a layout canary per run; quarantine on drift [G-22, guard 14].
- **PL-7 Price archive.** The same exchange data as the existing 1d cache (`btc_1d` path); coverage threshold before a horizon is calibrated, recommended 95% of scored coin-days [G-16, K-18].
- **PL-8 Trial register.** Under the data root, never pruned, sha256 chain; the `daily_facts` writing pattern [R9.6].
- **PL-9 Shadow record names** that neither the reader nor the T150 guard can confuse with the live record [R9.7]. (v2.1: the shadow profiles are the directive's four, `v4_live`, `v4_challenger_bayes`, `v4_equal_weight` and `v4_early_only`, mapped onto Q3's answer: under Q3 A, `v4_live` is the v4 shadow until the owner switches, and the live v3 record stays as it is.)
- **PL-10 Calibration compute.** Libraries already in the API only; runs weekly as an offline job (v2.1, from the directive), on demand and on the reminder dates; never at request time; results and provenance written atomically and served read-only, following the offline compute and provenance pattern of the pair screener (ADR-8) [R9]. The existing Benjamini-Hochberg helper takes pair results, so reuse needs a thin adapter.
- **PL-11 Map files.** Coin-to-contract and coin-to-repo maps pinned like the DefiLlama map; Electric Capital taxonomy as the repo source [S-02, S-06]. (v2.1, mandate: each entry is approved on the coin's Telegram card and stored in the PC-local coin metadata file that slice B creates; slice B already stores CoinGecko's contracts and repository links as unverified, and this program verifies them; no map change needs a repo edit.)
- **PL-12 Perp boundary.** Reuse the perp transport and archive readers; write only to the attention store; nothing under the perp cache; no perp wording on /narrative [G-11, D-33].
- **PL-13 Reddit module (only if Q6 option B).** A named, narrow HTTP exemption in the Reddit guard; check that Monid's URL does not match the guard's Reddit-endpoint pattern (probe P-01) [guard 12]. (09-12-26: not needed. Q6 A skips Reddit in v4, so the Reddit guard stays as it is.)
- **PL-14 Web.** New charts added to the chart guard list; routed bodies for every new state; the narrative seeder made self-checking [G-40, G-41, I-04]. (09-12-26: the owner's UI guardrail G-UI in Owner Decisions binds every new chart and island.)
- **PL-15 Probe records.** New sources write probe records through the existing recorder after the verifier; supervisor-fetched sources join the probe-exempt set like the existing worker-fetched stores [R1.2].
- **PL-16 Fetch side (v2.1).** Since D-36 moved all collection to the PC (07-12-26), retire the GitHub side from the Discovery config's fetch-side check and wiring check, keeping the check itself.
- **PL-17 Point-in-time membership (v2.1).** Calibration reads membership and states from slice B's point-in-time record when it exists for a day, and from the frozen records otherwise; a day with neither is not a clean day.

## Open Questions

None. All 17 questions were answered on 09-12-26 (every one option A) and are recorded in Owner Decisions.

## Background / Research Findings

Everything below is engineer-facing support for the sections above. The full evidence, with how each number was checked, is in RESEARCH v2.

### B1. Current system (verified 08-12-26, read-only)

- **Discovery engine** [R1.1]: weights v3 (trends 25, reddit 20, xsearch 15, exchange_activity 15, wikipedia 10, defillama 5, github_dev 0; sum 90); search group = trends + wikipedia; early sources = trends, reddit, xsearch; `fallback_coverage_only` true. Change = mean of the last 7 points over the mean of the window before them, minus 1, anchored to the source's newest point (lag up to 3 days). Rising at +10%. A group adds its weight once when at least half of it is rising. The threshold flag needs an early source rising, rising weight at least 60% of covered weight, and covered weight at least 30. The exchange slot is the sub-weighted mean of each venue's own change (40/25/15/20), never summed.
- **Gates** [R1.2]: probe records; the live history gate is 90 points (the 30-day `min_history_days` is for the history chart only); first write wins; evidence row before value; `known_at_time` drops backfilled or late points but **keeps points without evidence** (G-15); zero only with a passing canary and a trailing median under 5.
- **Frozen records** [R1.3]: one per window per day, first write wins, config hash and weights version; the T150 guard ties each committed day to its own weights; D-24 reminders on 18-01-27 and 18-04-27.
- **What feeds Discovery** [R1.4]: Reddit and X off (D-36), so at most 55 of 90 points; Trends is the only early source; 9 coins wait for a Trends keyword (D-30) and can never be flagged.
- **Mindshare** [R1.5]: 5 keyword narratives, sources pytrends, CoinGecko and Reddit; route exists, **no page reads it**. Discovery uses the 11 coin narratives.
- **Collection** [R1.6]: everything on the PC (D-36). The 07:40 launcher's 10 steps freeze the signal in **step 1**, before Trends, exchange volume and Reddit run (G-44). The in-API spot worker fetches Binance, Coinbase, Kraken and DefiLlama. Budgets are one tumbling window per key. The digest goes out at 08:00 Brussels; quiet hours 23:00 to 07:00. Attention keys load only in the attention launcher, step by step.
- **Universe and prices** [R1.7]: 14 universe snapshots, no prices; 1d OHLCV cache coverage of the universe unverified; `btc_1d` backfillable.
- **Perp** [R1.8]: BTC and ETH only, local only; reusable transport and archive readers; attention's own Hyperliquid volume dates a rolling 24 hours as the previous UTC day (G-10).
- **Web** [R1.9]: /narrative with My baskets, Discovery and New coins; charts are Svelte islands; 13 narrative component test files.
- **Guards** [R1.10]: 16 guard files, including the five found in v2 (Reddit collector modules, pure collector modules, import boundary, attention deploy shape, web freshness and chart coverage).
- **Baseline** [R1.11]: the 13 Windows network failures of 02-11-26 have a fix in the tree; the 06-12-26 full run lists 9 older failures, one of them (`test_sources_finish_status`) in this blast radius; Playwright runs only on the PC.

### B2. Functional requirements (numbered; each cites its research grounding)

**Scoring**
- **FR-1 Per-source settings.** Smoothing k, rising threshold, breadth floor and history gate are per-source settings, versioned with the weights. Defaults reproduce v3 exactly: k 0, threshold 10, no floor, 90 points [G-06, G-07, V-06]. → AC-1, AC-3
- **FR-2 Effective attention.** For voice sources: U distinct voices with at least one matched mention that day; C3 = share of the coin's matched mentions by its three most active voices, computed before the 3-per-author cap; A_eff = U x (1 - C3); 3 or fewer voices give A_eff 0, stored as a measured value [F-2, BC-17]. → AC-2
- **FR-3 Breadth floor.** Distinct voices over the last 7 days below the floor (8 Telegram, Farcaster, Reddit; 3 YouTube, news, TikTok) gives "low breadth": change shown, nothing added to covered or rising weight. DEX: fewer than 50 transactions a day, counting only pools with at least USD 50,000 liquidity [F-3, S-02, G-31]. → AC-3
- **FR-4 Not applicable.** Per coin and source, from the map files: no perp market on either venue, no DEX token, no mapped repository, no DefiLlama protocol. Not applicable is excluded from covered weight and from missing counts, and never read as 0 [S-02, S-03, S-05, S-06]. → AC-3
- **FR-5 Groups and early set.** Groups: search (trends, wikipedia) and video (youtube_channels, tiktok_rotated); a group counts once. Early set: exactly the phase 1 to 3 slots (telegram_channels, dex_activity, perp_oi, defillama, github_dev, news_gov, farcaster); a late source can never be early [F-5, BC-19]. → AC-9
- **FR-6 Venue slots.** `fallback_coverage_only` stays. The perp slot is the sub-weighted mean of each venue's own OI change (Q3c), rescaled over venues with data. From v4, the spot slot follows Q3b [V-19, BC-22]. → AC-10
- **FR-7 History gate.** Versioned rule (Q4). Before the gate a coin-source reads "young" with the first date it will count [G-03, V-18]. → AC-7
- **FR-8 Shadow scoring and readiness.** v4 (and, later, the calibration profiles of R9.7) scored and frozen daily per window under their own names, never served as live. A readiness report per coin type: coverable v4 weight and the share of coins able to reach 30 [G-02, V-17]. → AC-8
- **FR-9 Switch.** A new version moves the old one into `weights_history` with its last day; history scores each day with its own version; the shipped-version test pin moves to v4 with v1 to v3 history [R1.3]. → AC-9

**Collection**
- **FR-10 Evidence for every point.** Every new store writes an evidence row per point (with `backfilled` and `collected_at`) before the value; calibration and point-in-time readers refuse a series without evidence [G-15]. → AC-7, AC-13 Amendment A-OI-1 (21-12-26, owner decision card "Count the open interest archive history so it scores today?": "Yes, count it (calibration excludes)"). Replaces the P1c rule that exchange OI archive rows are chart history only: rows of `perp_oi_binance` written by `binance-metrics-archive` or `binance-oi-hist-1d`, and rows of `perp_oi_cex` written by `bybit-oi-1d` or `okx-oi-1d`, count toward the perp_oi history gate and scoring although flagged backfilled, because they are the venue's own published daily number and are never revised (no look-ahead). Calibration keeps excluding every backfilled row, and every other store keeps the known-at-time rule (`registry.SCORING_ARCHIVE_METHODS`; test `test_oi_archive_scoring`). Amendment A-GH-1 (21-12-26, owner decision card "Count GitHub's first-run commit history so new coins score from day 1?": "Yes, count GitHub"). Rows of `github_dev_ev` written by `github-graphql-28d` count toward the github_dev history gate and scoring although flagged backfilled: the first-run 27-day backfill is a rolling 28-day author count rebuilt from commit timestamps, the same number a live run on that day would have produced. Calibration keeps excluding them; the mention sources (telegram_channels, news_gov, youtube_channels, reddit, farcaster, tiktok_rotated) and dex_activity stay live-only.
- **FR-11 Zero rule for voice sources.** 0 only when every listed channel or feed was read back past the UTC day start, the pass canary returned data and the trailing median is under 5; per-channel coverage recorded [R1.2, S-01, S-07]. → AC-4. Amendment A-P1b-1 (15-12-26, owner catch 4 of the INNOVATE-P1 review and owner decision 1 of the PLAN-P1b review). (a) Coverage: the rule 'every listed channel or feed' becomes 'at least 90 percent of the effective listed channels or feeds (integer rule: reached x 10 >= listed_effective x 9; entries with an open removal card leave the denominator; with more than 20 percent of the list suspended, or a start after 06:30 UTC of the next day, nothing is written), a pass canary returned data, and the coin's trailing 28-day median is under 5 or the coin has no stored value in those 28 days'; below that, or with an unreadable store, the day or the coin is missing, never 0; a missing day is not backfilled and is a gap in the history gate; per-channel coverage is recorded in the day's completeness document and its counts in each coin-day evidence row. (b) Voice independence: every Telegram voice has a kind from {news-wire, research, onchain, trader, defi, memecoin, airdrop, ecosystem-community, asia-desk, aggregator}; official project channels and exchange channels are refused; at most 5 news-wire channels; news entries are independent outlets or governance forums.
- **FR-12 Rolling numbers.** Stored with their window end time; counted only at a whole number of days within the tolerance (PL-4) after the previous counted point; never stored or shown as a closed UTC day; durations only, no hour-of-day logic [G-10, G-37, K-21]. → AC-4
- **FR-13 Request ledger.** Every request counted, retries and empty answers included: Monid at most 45 in any 60 minutes and 200 per UTC day across Reddit, TikTok and YouTube; Binance futures data at most 1,000 in any 5 minutes, reading `X-MBX-USED-WEIGHT-1m`; Hyperliquid at most 1,200 weight a minute; GitHub reads `rateLimit` on every query; YouTube at most 10,000 units a day and never `search.list`; Telegram at most 1 request per 2 s. 418 or 429: the source stops until the next UTC day [G-12, G-29, BC-03, BC-08, BC-11 to BC-13, BC-30]. → AC-6
- **FR-14 Time budgets.** Each source has a time budget; when it runs out the source is "partial" for the day and the pass continues [R8.3, K-10]. → AC-19
- **FR-15 Freeze timing.** Frozen records per Q15, each listing the newest date used per source [G-44]. → AC-19
- **FR-16 Matcher.** Coin aliases from the existing keyword, title and query files plus cashtags; D-30's ambiguous coins need a crypto context word; watching coins (D-31) are matched but not scored; message text discarded after matching; voice ids stored as salted HMAC hashes under a neutral key (never `author` or `username`) [BC-16, K-05, G-39]. → AC-5, AC-18
- **FR-17 Telegram transport.** Public web preview only, `?before=` paging, the honest User-Agent, a parser the API already has, a layout canary, quarantine on drift [S-01, G-22]. → AC-17
- **FR-18 Source registration.** Each new source has a dataset entry (plain-English name, report group, sections served, recovery mode, budget key, credential flag), a switch off by default, a probe record, a sources panel row, and a recorded terms decision before it can be switched on [R1.6, guard 2, A-02]. → AC-16, AC-18
- **FR-19 Trends unchanged.** One approved keyword per coin, the T203 budget, no batching; a 2-day rotation only beyond about 150 coins [BC-06, S-09]. → AC-6
- **FR-20 Source end.** An end date per source; after it, state "ended", weight leaves covered weight, frozen days unchanged [BC-02, K-13]. → AC-16
- **FR-21 Daily close archive.** Closed UTC daily close per scored coin and BTC, first write wins, evidence row, backfill flagged; coverage report per horizon [G-16, R9.1]. → AC-13

**Mindshare and context**
- **FR-22 Mindshare v2.** Fractional (F-6) and capital-neutral (F-7) shares per source per day, skip-missing mean across sources, renormalised to 100%; change over the matched cohort (F-8); narratives per Q1; sources per Q14; "low data" under 3 ok coins; v2.1: each narrative also shows the 95th-percentile winsorised mean and the median of its coins' values [V-08, V-10]. → AC-12
- **FR-23 Context facts.** Funding, taker ratio, long/short ratio, buy share, DEX share of volume, liquidity growth and views are stored and shown, never scored [S-02, S-03]. → AC-11
- **FR-24 Context metrics.** Participation breadth = rising source groups out of groups with data (count); coverage ratio = coins ok over coins in the narrative; early versus late = ln(1 + E/100) - ln(1 + L/100); prior 7-day excess return versus BTC with its numeric range [F-9 to F-11, G-18]. → AC-11
- **FR-25 Wording.** Numbers, units and numeric ranges only; no "triggered" or "confirmed" in the narrative package; no badges, agreement scores, state labels or rankings built from context metrics [D-2, G-19, G-24, G-45]. → AC-11, AC-17

**Calibration**
- **FR-26 Clean coin-days** as R9.3 [K-08, K-09]. → AC-13
- **FR-27 Method**: purged walk-forward folds, purge H - 1, embargo max(7, ceil(0.01 T)), fold-local ranking and winsorising, Newey-West lag H - 1, circular block bootstrap with block H, leakage canary [R9.5, V-14, V-16]. → AC-13
- **FR-28 Trial register** as R9.6 [V-11]. → AC-13
- **FR-29 Checks and objective**: gates 1 to 5 of R9.5; objective F-12 with weights in [0, 0.35] summing to 1, shrinkage lambda(T_eff), at most 5 points per quarter; grid of 24 cells counted in M [G-04, G-05, V-11 to V-13, BC-23]. → AC-14
- **FR-30 Output**: the read-out table of R9.8; one Telegram note per report through the notifier; nothing applied [D-22, D-24, BC-28]. → AC-15

**Platform**
- **FR-31 Responses**: additive fields only; every route in the router contract with chart health; mindshare and calibration fields free of verdict words [guards 1 and 7]. → AC-17
- **FR-32 UI**: sources panel for every configured source and the 9 states; context columns; Mindshare view (Q2); calibration read-out; every chart with its status component and on the chart guard list; 375, 768 and 1280 px [R1.9, G-40, G-41]. → AC-20
- **FR-33 Keys**: per-purpose DPAPI key files, loaded only around the steps that need them (Q12), redacted everywhere, covered by deploy-shape tests [G-35, guard 15]. → AC-18

### B3. Data shapes (requirement level; final names in PLAN)

- **Coin-day reading (voice source)**: date, value (A_eff), voices (U), top-3 share (C3), mentions, channels listed, channels read to day start, method, collected_at, backfilled, state.
- **Coin-day reading (rolling source)**: window_end (UTC time), value, counted (yes or context only), method, collected_at, state.
- **Evidence row**: the existing fields (value, n, span_hours, capped, pagecap, spike, method, collected_at, backfilled) plus, for voice sources, voices, top-3 share and channel coverage.
- **Discovery coin row, added fields**: per source {change, state, as_of, smoothing, threshold, floor}; context {groups_rising, groups_with_data, coverage_ratio, early_vs_late, prior_excess_7d {value, range_low, range_high}}; facts {funding, taker_ratio, long_short, buy_share, dex_share, views}.
- **Frozen record, added fields**: profile (live, v4 shadow, calibration candidate, equal weight), newest date per source.
- **Readiness report**: per coin type {coverable weight, share of coins reaching 30}; per source {first counting date per window}.
- **Sources panel row, added fields**: state, requests used and limit per ledger window, coverage of the universe, switch, terms decision recorded, end date.
- **Mindshare v2**: per narrative {share_fractional, share_capital_neutral, change_matched, coins_ok, coins_total, status ok or low data}; sources used; date.
- **Calibration read-out**: per horizon {rows: source, current weight, suggested weight, change in points; checks: value and pass for gates 1 to 5; trials M; T_eff; date range; outcome: suggestion, diagnostics only, no suggestion}.
- **Trial record**: id, time, config hash, grid cell, horizon, fold scheme, T, T_eff, IC mean, Newey-West t, DSR, BH q, PBO, outcome, previous hash.
- **Close archive row**: date, symbol, close, source, collected_at, backfilled.
- **Ledger entry**: limit key, sent_at, units, outcome class (ok, empty, 4xx, 5xx, timeout).

No field is named "triggered" or "confirmed", and no stored row has an `author` or `username` key.

### B4. Validation rules

- **Weights config**: known sources only; weights 0 or more; groups disjoint and non-empty; early set within the seven phase 1 to 3 slots; no late source (trends, wikipedia, youtube_channels, tiktok_rotated) in the early set; smoothing 0 to 50; threshold 1 to 200 (percent); floor a whole number 0 to 100; history gate rule known; version an increasing integer; history dated and ordered; unknown keys refused (extends the existing rejection table).
- **Curated lists**: each entry public, unique, with a stable id; size bounds (Telegram 50, YouTube 80 channels, Farcaster 20, news 15 feeds, newsletters 40, forums 15); a removed entry is reported, not silently dropped.
- **Map files**: chain ids known; contract addresses in the chain's format; repository names `owner/name`; each mapping owner-reviewable as a diff; a coin may map to "none" (not applicable).
- **Responses**: content type and shape checked on every answer; an HTTP 200 with a throttling text body is a failure (GDELT, Wikimedia); a 402 means a paid endpoint and stops that call.
- **Calibration inputs**: T_eff computed per horizon; grid cells listed before a run; every run appended to the register before its result is shown.

### B5. Formulas and golden vectors

F-1 to F-12 in RESEARCH R5. Golden values the tests use:

| Case | Expected | Vector |
|---|---|---|
| Breakout, quiet coin, bot raid, small numbers | +168.62%, +4.00%, -47.17%, +27.27% (k 0 gives +300%) | V-01 to V-04 |
| k on existing sources (Trends 2 to 10; Wikipedia 1,200 to 1,500; volume 5e7 to 6e7) | k 0: +400.00 / +25.00 / +20.00; k 5: +114.29 / +24.90 / +20.00 | V-06 |
| Effective voices needed from a base of 0 | +35% at 1.75; +10% at 0.5 | V-07 |
| Mindshare | fractional 78.57 / 16.67 / 4.76; capital-neutral 41.47 / 33.63 / 24.90 | V-08 |
| Early versus late | +0.2877 / +0.3567 / +0.3355 / -0.2877 | V-09 |
| Matched cohort | 0.00% (naive +7.01%) | V-10 |
| Noise curve | best of M under no signal: 1.19 (5), 1.98 (24), 2.53 (100), 3.26 (1,000) | V-11, V-12 |
| Clean days for T_eff 26 | H 3 / 7 / 14 / 30: 78 / 182 / 364 / 780 | V-13 |
| Embargo | 7 days up to T = 700 | V-16 |
| v4 coverable weight on day one | 27 / 19 / 14 | V-17 |
| Perp slot | +20.00% (50/50), +22.00% (60/40), +30.00% (one venue); summed +26.67% never | V-19 |

### B6. Source table (v4 as proposed by the blueprint, with the research corrections)

| Source | Phase | v4 weight | Early | Group | k | Threshold (Q5 A) | Floor | History | Key | Calls a day at N = 150 | Limit | Probe |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| telegram_channels | 3 | 16 | yes | | 5 | 35 | 8 channels | backfill by `?before=` | none | 100 | 1 per 2 s [BP] | P-02 |
| dex_activity | 2 | 14 | yes | | 0 | 10 | 50 tx a day; USD 50k pools | forward-only | none | 12 | 60 a minute | P-05 |
| perp_oi | 2 | 12 | yes | | 0 | 10 | not applicable without a market | Binance archive; Hyperliquid forward-only | none | 303 | 1,000 per 5 min; 1,200 weight a minute | P-06 |
| exchange_activity | 4 | 10 | no | | 0 | 10 | | existing | none | existing | existing | |
| defillama | 2 | 8 | yes | | 0 | 10 | not applicable without a protocol | existing | none | existing + 4 | keyless | |
| github_dev | 1 | 8 | yes | | 5 | 10 | not applicable without a repo | backfill from commits | read-only token | 10 | 5,000 points an hour | P-04 |
| news_gov | 1 and 3 | 8 | yes | | 5 | 35 | 3 voices | mixed | none | 80 | Discourse 50 per 10 s [BP] | P-11 |
| reddit | 4 | 6, or 0 under Q6 A | no | | 5 | 35 | 8 voices | short | Monid key | 50 (Q6 B only) | Monid | P-01 |
| trends | 5 | 5 | no | search | 0 | 10 | | existing | none | about 150 | undocumented | |
| youtube_channels | 5 | 3 | no | video | 5 | 35 | 3 channels | uploads playlist | API key | 90 units | 10,000 units | P-03 |
| tiktok_rotated | 5 | 2 | no | video | 5 | 35 | 3 creators | none | Monid key | 75 to 100 | Monid | P-01 |
| farcaster | 1 and 3 | 4 | yes | | 5 | 35 | 8 voices | cursor paging | Neynar key | 60 | 600 a minute | P-07 |
| wikipedia | 5 | 4 | no | search | 0 | 10 | | existing | none | 150 | serial | |
| coingecko | | fallback only | | | | | | partly | Demo key | 2 + trending | 100 a minute; 10,000 a month | P-08 |
| xsearch | | 0 | | | | | | | | 0 | | |

Weights sum to 100 (94 under Q6 A; weights need not sum to 100 since T130). Early 70, middle 16 (10 under Q6 A), late 14.

### B7. Budgets, schedule and runtime

- **Ledger keys** (FR-13): `monid` (any 60 minutes at most 45; UTC day at most 200), `binance_futures_data` (any 5 minutes at most 1,000), `binance_weight` (a minute at most 2,400), `hyperliquid` (a minute at most 1,200 weight), `github_graphql` (hour points from `rateLimit`), `youtube_units` (UTC day at most 10,000), `telegram_preview` (spacing 2 s), `dexscreener` (a minute at most 60).
- **Night slots** (Q12 A): Monid in at least 3 slots spaced so that any 60 minutes holds at most 45 requests (TikTok 100 a day needs 45 + 45 + 10); YouTube, Farcaster and GitHub once each after 00:00 UTC.
- **Morning window**: 07:40 start, 08:00 digest. Estimated sequential runtime of all sources at N = 150 is about 17 minutes [R8.3], leaving about 3 minutes; sources move into night slots until the measured morning pass (H-03) fits with margin.
- **Universe sizes** [R8.1]: calls at N = 100, 150, 200 and 300 stay under every limit; Monid is the binding limit (TikTok rotation lengthens with N), then Binance futures data (600 calls at N = 300, paced to stay under 1,000 in any 5 minutes).

### B8. Calibration protocol (summary of RESEARCH R9)

Labels: forward excess return versus BTC at H 3, 7, 14 and 30 days on the close archive; late-funnel attention change; flag hit. Membership as of each day from the frozen records and, from slice B onwards, the point-in-time universe record (PL-17). Clean coin-days only (R9.3). Data gate T_eff at least 26 per horizon. Purged walk-forward folds with embargo, fold-local statistics, Newey-West and block bootstrap. Gates 1 to 5. Objective F-12 with the owner's prior and shrinkage. Trial register with a hash chain; M counts every trial. Shadow profiles: live, v4 prior, calibration candidate, equal weight. Output: read-out table and one Telegram note; nothing applied.

### B9. Failure modes

| Failure | What the owner sees | What is stored | Recovery |
|---|---|---|---|
| Provider down or 5xx | Source "missing" for affected coins | Nothing for the day (no zero) | Next run; supervisor gap healing for backfillable sources |
| 429 or 418 | Source "paused" with the reset time | Ledger entry | Stops until the next UTC day |
| Quota spent | "Paused (budget)", not stale | Ledger | Resumes after the window |
| Telegram layout change | Source "missing" plus an alert | Nothing; quarantine record | Parser fix; layout canary |
| Empty pages for a channel | Channel coverage below 100%, coin "partial" | Coverage record | Next run |
| Rolling snapshot outside the spacing | Day "missing" for that source | Point kept as context only | Next day |
| PC off overnight | Night slots run after boot; late data counts the next day | Normal | Automatic |
| Slow source | "Partial" | What was collected | Next run; consider a night slot |
| Key missing or invalid | Source "switched off" with reason; one alert | Nothing | Owner runs the key setter |
| Switch off | "Switched off" | Nothing | Owner switch |
| Terms decision missing | Cannot be switched on | Nothing | Owner records the decision |
| Source end date reached | "Ended"; weight rescales away | Nothing new | None needed |
| Bad weights config | Refused with reason; last valid version stays live | Nothing | Owner fixes the file |
| Two launcher runs at once | Second run not started (IgnoreNew) | Normal | Automatic |
| Torn write | Unreadable tail skipped; next write starts a clean line | Partial line ignored | Automatic |
| Missing close price | Calibration label missing, counted in the report | Nothing | Archive backfill |

### B10. Security, privacy and terms

- Keys: DPAPI files per purpose, set with key-setter scripts, loaded only around their step (guard 15), redacted in every log (existing redaction helpers). No key in commits, prompts, payloads or test output.
- Personal data: no message text after matching, no author names, no profile data; voices as salted HMAC hashes with the out-of-repo salt (existing Reddit pattern) under a neutral key.
- Identity: one honest User-Agent; no browser user agents, no evasion vocabulary, no rotating proxies (guards 12 and 13).
- Terms: each provider's terms read by the owner before its switch goes on (P-09, A-02): Telegram, YouTube API Services (storage and refresh rules), Monid (no SLA), Neynar, DexScreener, GitHub. Sources stay off without a recorded decision.
- Network in tests: every new test module denies the network; providers are faked through the mock transport; live checks only as opt-in integration tests run by the owner on the PC (D-32: no live probes by agents).

### B11. Test grounding

Scenario strategy and grounding are in RESEARCH R10; each scenario extends a named harness. Criterion to scenario map:

| AC | Fully-Automated | Hybrid | Agent-Probe | Existing harness extended |
|---|---|---|---|---|
| AC-1 | T-01 | | | `test_committed_frozen_records_are_byte_identical`, `test_without_new_keys_scoring_is_v1` |
| AC-2 | T-02 | | | `score` and `data_for` helpers |
| AC-3 | T-03, T-04 | | | `world`, `put_change`; spot volume "not listed" tests |
| AC-4 | T-05, T-06 | | | `test_zero_needs_canary_and_low_median`, `test_hyperliquid_forward_single_point` |
| AC-5 | T-07 | H-02 | | new corpus (I-05) |
| AC-6 | T-08, T-09 | | | `test_rate_limit_circuit_skips_rest_without_requests`; clock-injected ledger (I-02); simulation (I-03) |
| AC-7 | T-10 | | | `test_backfilled_flag_excludable`, `test_known_at_time_honours_the_lag_map_for_live_stores` |
| AC-8 | T-12, T-13 | | | `test_snapshot_equals_live_result`, `test_changed_config_is_reported_not_written` |
| AC-9 | T-11, T-14 | | | `test_invalid_v2_config_is_rejected`, `test_history_scores_each_day_with_its_version` |
| AC-10 | T-15 | | | exchange composite tests |
| AC-11 | T-16, T-17 | | | `score` helper |
| AC-12 | T-18 | | | `test_mindshare_golden_shares_sum_to_one`, `test_mindshare_correct_at_15_narratives` |
| AC-13 | T-19, T-20, T-21 | | | `test_first_observation_wins`, daily facts append tests |
| AC-14 | T-22 | | | synthetic worlds (I-06) |
| AC-15 | T-23 | | A-03 | notifier tests with the fake Telegram API |
| AC-16 | T-24, T-27 | H-04 | | sources and sources-health tests, `test_pc_off_gap_rescales_not_zero` |
| AC-17 | T-25, T-28 | | | all guard files and their planted negatives; `test_payload_is_additive` |
| AC-18 | T-26 | H-05 | A-02 | redaction tests, `deny_network`, deploy-shape tests |
| AC-19 | T-31, T-32 | H-03 | | simulation (I-03); launcher shape test (I-10) |
| AC-20 | T-29, T-30 | | A-01 | narrative component tests; `narrative.spec.ts` "every state"; self-checking seeder (I-04) |

Test tiers: scoring slices RT3; key, deploy and new public response slices RT4 (Playwright, evidence pack, owner acceptance or a recorded agent probe). Record the per-file baseline before the first change (G-42). Known-Gap: none.

### B12. Dated timeline (earliest dates; every week a source starts later moves its dates a week)

| Date | What happens or becomes possible | Grounding |
|---|---|---|
| 22-12-26 | Earliest start of keyless collection (P1), if P0 is merged by then | V-18 |
| 04-01-27 | Under Q4 A, a source started 22-12-26 counts in the 7-day view | V-18 |
| 18-01-27 | D-24 first reminder: diagnostics only (coverage, breadth-blocked share, lags, readiness) | V-15, R9.4 |
| 27-01-27 | Under Q4 A, that source counts in the 30-day view | V-18 |
| March 2027 | Reddit's public Data API closes | BC-02 |
| 21-03-27 | Under Q4 B (or for the 90-day view), that source passes the 90-point gate | V-18 |
| 18-04-27 | D-24 second reminder: 3-day horizon calibratable on the existing four sources; 7-day horizon short | V-15 |
| 23-04-27 | 7-day horizon reaches T_eff 26 on D-24 records, if no day is missing | V-15 |
| about 28-06-27 | First 7-day calibration that includes sources started 22-12-26 | V-18 |
| 29-10-27 | First 14-day calibration on D-24 records | V-15 |
| 03-01-29 | First 30-day calibration on D-24 records | V-15 |

### B13. Traceability matrix (finding to requirement to criterion to scenario)

| Finding | Requirement | AC | Scenarios |
|---|---|---|---|
| G-07, V-06 smoothing would change today's numbers | FR-1 | AC-1, AC-2 | T-01, T-02 |
| BC-17, BC-32, V-01 to V-04 effective attention | FR-2 | AC-2 | T-02 |
| F-3, G-31, K-06 breadth floor | FR-3 | AC-3 | T-03, H-04 |
| S-02, S-03, S-05, S-06 not applicable | FR-4 | AC-3 | T-04 |
| BC-19, G-01 v4 table and v3 starting point | FR-5, FR-9 | AC-9 | T-11, T-14 |
| BC-22, G-09, V-19 venue slots | FR-6 | AC-10 | T-15 |
| G-03, V-18 history gate | FR-7 | AC-7 | T-10, T-13 |
| G-02, V-17 v4 dead zone | FR-8 | AC-8 | T-12, T-13 |
| G-15 evidence-less points kept | FR-10 | AC-7, AC-13 | T-10, T-20 |
| R1.2 zero rule | FR-11 | AC-4 | T-05 |
| G-10, G-37, K-21 rolling numbers | FR-12 | AC-4 | T-06 |
| G-12, G-29, G-43, BC-03, BC-08, BC-11 to BC-13 limits | FR-13 | AC-6 | T-08, T-09 |
| R8.3, K-10 morning window | FR-14 | AC-19 | T-31, H-03 |
| G-44 freeze timing | FR-15 | AC-19 | T-32 |
| BC-16, K-05, G-39 matcher | FR-16 | AC-5, AC-18 | T-07, H-02, T-26 |
| G-22, guards 13 and 14 Telegram transport | FR-17 | AC-17 | T-25 |
| R1.6, guard 2, P-09 registration and terms | FR-18 | AC-16, AC-18 | T-24, T-25, A-02 |
| BC-06, G-21 Trends | FR-19 | AC-6 | T-09 |
| BC-02, K-13 Reddit's end | FR-20 | AC-16 | T-27 |
| G-16, K-18 price archive | FR-21 | AC-13 | T-19 |
| G-17, F-6 to F-8, V-08, V-10 mindshare | FR-22 | AC-12 | T-18 |
| S-02, S-03 context facts | FR-23 | AC-11 | T-16 |
| G-18, V-09 early versus late | FR-24 | AC-11 | T-17 |
| G-19, G-24, G-45, D-2 wording | FR-25 | AC-11, AC-17 | T-17, T-25 |
| R9.3, K-09 clean days and survivorship | FR-26 | AC-13 | T-19, T-20 |
| R9.5, K-08 leakage | FR-27 | AC-13 | T-20 |
| R9.6, V-11 trial count | FR-28 | AC-13 | T-21 |
| G-04, G-05, BC-23, BC-29, V-11 to V-13 checks | FR-29 | AC-14 | T-22 |
| D-22, D-24, BC-28 owner control | FR-30 | AC-15 | T-23, A-03 |
| Guards 1 and 7 responses | FR-31 | AC-17 | T-25, T-28 |
| R1.9, G-40, G-41 UI | FR-32 | AC-20 | T-29, T-30, A-01 |
| G-35, K-15, guard 15 keys | FR-33 | AC-18 | T-26, H-05 |
| BC-09, K-03 Neynar scope | FR-18 (off until P-07 passes) | AC-16 | H-01 |
| BC-04, G-38, D-32 Arctic Shift | Out Of Scope | AC-17 | T-25 |

### B14. Risks carried into PLAN

The highest of RESEARCH R11, with the owner-visible effect:

- **K-05 homonyms** (H): a common word could look like a rising coin. Mitigated by the precision corpus, breadth floors and owner-reviewed aliases.
- **K-07 overfitting** (H): a calibration could find a pattern in noise. Mitigated by counting every trial and the five checks; suggestions are never applied automatically.
- **K-08 leakage** (H): values known only later could make the past look predictable. Mitigated by evidence on every point, the canary and fold-local statistics.
- **K-01, K-02 provider changes** (H): the Telegram preview or Monid's free tier can change without notice. Mitigated by quarantine, clean ending and rescaling.
- **K-12 privacy and terms** (H): mitigated by hashes and counts only, guards and the owner's terms decisions.
- **K-10, K-21 time** (M): the morning window is tight and the PC may be off at night. Mitigated by time budgets, night slots, the spacing rule and freezing after collection.
- **K-14 premature switch** (M): mitigated by the readiness report.

### B15. Owner intent (verbatim, 08-12-26)

1. "understand the site , read the md file - this is the upgrade for the narrative section on the site , i want you to spec this , go deep"
2. "make sure it uses the skills that are available in the project to create the spec , see riper 5 structure"
3. "redo the spec , i put usage on max , i want deeper spec and really deep integration of the research findings"

### B16. Change log

- **v1 (08-12-26)**: first program SPEC; 11 open questions; RESEARCH v1 summarised the blueprint.
- **v2 (08-12-26)**, at the owner's request for a deeper SPEC with deep integration of the research:
  - Every requirement now cites its research grounding; 33 numbered functional requirements and a traceability matrix (B13) link each finding to a requirement, a criterion and a scenario.
  - New findings that change the design: the frozen record is taken before most collection steps (G-44, Q15); attention keys may load only in the attention launcher, which shapes where Monid's hourly slots can run (G-35, Q12); Arctic Shift is excluded by D-32 and a guard (G-38); pure collector modules may not read an hour of the day, so the rolling-number rule became a spacing rule (G-37); D-2 also bans agreement views and state labels (G-45); a Reddit series started now would reach its gate in the month Reddit closes (Q6); the 08:00 digest bounds the morning window (AC-19).
  - Corrected: the test baseline (the 13 Windows failures are fixed; one older failure sits in the blast radius, G-42); the web guard file exists (G-32).
  - Criteria rewritten with reference values (golden vectors) and concrete limits; scenarios now name the existing tests they extend; Hybrid and Agent-Probe scenarios carry their reasons.
  - Open questions grew from 11 to 17, each with options, consequences and a recommendation; Q12 to Q15 are new, Q3b and Q3c split out of Q3.
  - Added: Owner Decisions (standing), Decisions Handed To PLAN (PL-1 to PL-15), source table, budgets and schedule, failure modes, calibration protocol, dated timeline.
- **v2.1 (08-12-26, evening)**, folding in slice C of the owner's follow-up directive (B17):
  - Owner Decisions: the mandate, the three slices, the point-in-time record from slice B, the weekly calibration run, and the parts of the directive that confirm existing requirements.
  - Q13's recommendation changes from a pull request to Telegram approval with a PC-local versioned weights file (mandate); Q9 reworded; notes on Q6 (Arctic Shift and D-32), Q7 (anchor batching), Q8 (named buckets), Q10 (later list changes in Telegram), Q12 (Monid and keyed slots) and Q14 (winsorised mean and median).
  - PL-1 (the directive's source names as aliases), PL-9 (the four profiles), PL-10 (weekly offline run), PL-11 (map entries approved on the card); new PL-16 (retire the GitHub fetch side) and PL-17 (point-in-time membership).
  - FR-22 and AC-12 add the winsorised mean and the median; AC-15 names the Telegram approval; B8 names the point-in-time record.
  - No acceptance criterion was added or removed (still 20); no open question was added or closed (still 17).
- **v2.2 (09-12-26)**, the owner's answers:
  - Q1 to Q15 with Q3b and Q3c answered, every one option A, and recorded in Owner Decisions; the research corrections CX-1 to CX-12 accepted; Open Questions "None"; Status READY.
  - The owner's quality guardrails recorded: G-UI for the P3 to P5 pages (checked against main 8b406b9) and G-GV for the golden vectors and pre-merge gates; both added to Constraints.
  - Text that waited on an answer now states it: the night-slot line in the daily pipeline, the keys constraint (Q12), In Scope (Q3b, Q6), PL-2 (Q12), PL-13 (not needed under Q6 A) and PL-14 (G-UI). D-31 notes slice B's rolling probation.
  - No acceptance criterion was added or removed (still 20).
- **v2.3 (15-12-26) amendment A-P1b-1**: (a) Coverage rule updated to 90% of effective listed channels/feeds (`reached * 10 >= listed_effective * 9`), open removal cards leave denominator, >20% suspended or start after 06:30 UTC skips, trailing 28-day median < 5 or no-history; (b) Voice independence closed kind set and exclusion of official project/exchange channels (at most 5 news-wire).

### B17. Follow-up directive delta (08-12-26)

The owner's follow-up directive splits the work into three slices. Slices A and B have their own SPECs in this folder; slice C is this program. The follow-up RESEARCH (N5) compares every Part 4 item with this SPEC; the result:

| Directive item (Part 4) | Status in v2 | v2.1 |
|---|---|---|
| Point-in-time universe record (`universe_pit/`) with data day and first-seen time | membership from the frozen records (R9.2) | starts in slice B (SPEC-B AC-B13); calibration reads it (PL-17, B8) |
| Daily table with effective voices `A_eff = U(1 - C3)`, smoothing k = 5, low breadth | FR-1 to FR-3, AC-2, AC-3 | unchanged |
| Fractional (1/M) and capital-neutral Mindshare | FR-22, AC-12 | confirmed; winsorised mean and median added |
| Matched-cohort chained deltas, pre-warmed history | FR-22 (F-8, V-10: naive +7.01%, matched 0.00%); watching coins matched but not scored (AC-5) | unchanged; slice B also collects the backfill sources for watching coins up to rank 120 |
| Participation breadth, coverage ratio, early versus late | FR-24, AC-11 | unchanged |
| `prior_7d_btc_excess_bucket` with names | FR-24 numeric ranges; Q8 | Q8 note |
| Weights v4 table | B6 (same weights) | PL-1 aliases |
| DexScreener at 300 a minute | BC-10: design at 60 a minute | unchanged until probe P-05 |
| Neynar 10M credits a month | BC-09 partly verified | unchanged |
| CryptoPanic RSS in the news group | BC-34: the API is not usable | the RSS feed needs its terms checked before Q10's list includes it |
| Reddit 6 with an Arctic Shift fallback | Q6, D-32, guard 12 | Q6 note |
| Trends 4+1 anchor batching | Q7, FR-19, D-30 | Q7 note |
| Monid slots 04:10 to 07:10; keyed collectors at 07:20 | Q12, BC-26, G-35 | Q12 note |
| Weekly `mysite-attention-calibration`; read-only `GET /api/narrative/calibration` with chart status | PL-10 on demand; Q9 A read-only table | PL-10 weekly; route in FR-31's router contract |
| Profiles `v4_live`, `v4_challenger_bayes`, `v4_equal_weight`, `v4_early_only` | R9.7 (live, v4 prior, candidate, equal weight) | PL-9 |
| Weight approval as a Telegram diff table | Q13 A: pull request | Q13 recommendation changed |
| Coin-to-contract and coin-to-repo maps | PL-11 pinned map files | PL-11: approved on the card, stored in slice B's coin metadata file |
| PC-only `fetch_side` and wiring check | the config still knows a GitHub side | PL-16 |
| Benjamini-Hochberg through the existing helper | PL-10 libraries in the API | PL-10 adapter note |

Corrections that apply here too (follow-up RESEARCH N3): `mindshare.py` lives in `api/analytics/narrative/`; the entity matcher and the calibration module are new files; the pair tests live in `api/tests/pair_trading/`; Wikimedia's 2026 limits are per hour and not fully published, so the Wikipedia slot keeps sequential calls at 0.5 s with Retry-After and an hourly cap (slice A).

---

## Phase-End Recommendation Gate (vc-agent-strategy-compare)

- **SPEC status**: all sections present; no open questions; **READY** (09-12-26).
- **Next step (the owner's order, 09-12-26)**: slices A and B ship first, because slice B starts the point-in-time record and the coin metadata file this program reads; then INNOVATE for P0 with the workflow strategy (option C), pausing at each phase's VALIDATE and owner gate. The owner can run the probes that can change a design choice at any time before then: P-01 (now for TikTok only, since Reddit is skipped), P-02, P-05, P-06, P-07 and P-10.
- **Score**: 7/7. Signals: S1 multi-package (api, web, deploy), S2 public API and keys, S3 several viable directions per P0 choice (ledger, freeze timing, gate rule, archive), S4 phase program (six phases), S5 owner asked for depth, S6 secrets and public API in the blast radius, S7 more than 5 files.
- **Strategy options for the program, starting with INNOVATE for P0:**

| Option | What | Agent count | Fit |
|---|---|---|---|
| A Sequential | One innovate agent (sonnet) for P0, then one agent per phase step | 1 for INNOVATE P0; about 7 per phase (I, P, PVL, E, EVL, UP, review) | Keeps P0's coupled choices in one head, but RESEARCH alone is 112 KB, so one context strains. |
| B Parallel subagents | Three innovate agents (sonnet): scoring settings and gates; ledger, scheduling and freeze; archive and evidence; the orchestrator merges | 3 + 1 merge for INNOVATE P0 | Faster, but the three share contracts (freeze, evidence, ledger) and may assume different ones. |
| **C Workflow (recommended)** | A deterministic pipeline per phase: INNOVATE fans out over P0's parts with a barrier step that reconciles the shared contracts, then PLAN, PVL, an owner gate (V5), EXECUTE (opus), EVL and UP; it pauses at every owner gate and before every merge | about 9 per phase (3 + barrier in INNOVATE, PLAN, PVL, EXECUTE, EVL, UP, review), about 54 for six phases | Fits a known, gated sequence; the barrier answers B's risk; sonnet everywhere except EXECUTE. |
| D Agent team | Named specialists (scoring, collection and operations, tests and guards) plus a lead, coordinating live | 4 members x 2 rounds = 8 per phase | Strong when choices interact mid-flight, but the owner gates already serialise the phases, so live coordination adds cost without much gain. |

```
Score: 7/7 (signals S1 to S7)
Recommended strategy: Workflow (automated pipeline), one phase at a time, pausing at owner gates
Agent count: about 9 per phase x 6 phases = about 54 for the program; 4 for INNOVATE P0
Model: sonnet for every agent except the EXECUTE leg (opus)
Cost guard: triggered (more than 30 agents over the program): breakdown shown above; each phase is confirmed at its VALIDATE gate
Rationale: a long, gated phase program with coupled contracts in P0 fits a pipeline with a reconciling barrier better than one context or unsynchronised fan-out.
```

## SPEC Gaps (inner-loop reference)

> **Convention note, not part of the umbrella SPEC body.** This program SPEC is frozen once INNOVATE/PLAN begins. When an inner-loop phase finds a scope gap against this SPEC, it does not edit this file: the phase report records the gap under its own `## SPEC Gaps` heading plus a backlog note, and the loop continues. UPDATE PROCESS scores SPEC achievement per acceptance criterion at closeout; any unmet criterion becomes a backlog note.
