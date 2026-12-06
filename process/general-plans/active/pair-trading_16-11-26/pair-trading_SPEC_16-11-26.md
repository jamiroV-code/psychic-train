---
name: spec:pair-trading
description: "Pair Trading section: relative-strength spaghetti chart over the full narrative top-100 eligible universe, long/short leg workbench with trading activity and evidence, altcoin headline feed, unlock and supply evidence, multi-coin catalyst timeline, market-conditions context. Free sources only, data not verdicts."
date: 16-11-26
feature: general-plans
metadata:
  node_type: memory
  type: spec
---

[MODE: SPEC]

# Pair Trading section - SPEC (umbrella)

**Status: SPEC complete, awaiting owner review and the next-phase command.** No open questions remain: OQ-1 was answered by the owner on 16-11-26 (option C, data now, suggestions later only with stronger evidence). This is not approval to build anything; INNOVATE, PLAN, VALIDATE and an explicit "ENTER EXECUTE MODE" still come first.

**TL;DR:** A new site section called Pair Trading helps you compare every coin that passes the narrative top-100 filters, pick a long leg and a short leg, and see the evidence around each leg: trading activity, headlines, token unlocks, other supply evidence, upcoming catalysts and market conditions. Everything is shown as dated, sourced data. Research did not validate any unlock threshold, any "days before the unlock" timing, or any rule that picks a timeframe from market speed, so none of those is built as a conclusion. By owner decision (16-11-26) the section shows data only; computed leg picks and timing suggestions stay a future feature that needs stronger evidence first.

This is an umbrella SPEC. It governs the whole section; delivery slices are decided later and do not get their own SPEC.

Facts are tagged VERIFIED (observed or computed in research), FROM-RESEARCH (documents or literature) or [INFERENCE].

Related work (planning considerations only, none is a required integration): the shipped cointegration page at `/pairs` (completed SPEC `pair-screener_25-09-26`), the perp trigger system (`perp-stance_10-11-26`, active, first slice not live), the paused `market-framework_13-10-26` SPEC, and the dataset approval workflow in `data-integration-tooling_13-10-26`. Plan discovery on 16-11-26 found no existing Pair Trading SPEC or plan.

---

## Summary

Today the site can compare at most 30 screener coins and can test a fixed list of 18 coins for cointegration. It cannot show the whole tradeable altcoin set side by side, it has no headline feed, no unlock or supply data, and no view of upcoming catalysts. The Pair Trading section adds these. You open it, see how every eligible coin has moved since a starting point you choose, pick one coin to hold long and one to hold short, and read the evidence for each leg in one place: trading activity per exchange, recent headlines, the next token unlocks measured several ways, other supply evidence such as staking and exchange balances, a timeline of dated catalysts across many coins, and numbers describing current market conditions. The section reports what is known, where it came from and how old it is, and says plainly when something is unknown. It does not place trades and it does not tell you which pair to take or when; you decided on 16-11-26 that such suggestions wait for stronger evidence.

## User Stories / Jobs To Be Done

| ID | Story |
|---|---|
| US-1 | As the trader, I want a section named Pair Trading, so that pair work has one home and the existing pages stay as they are. |
| US-2 | As the trader, I want the section to use every coin that passes the narrative top-100 filters, including coins that are not listed on a particular exchange, so that I am not shown a smaller exchange-only list by mistake. |
| US-3 | As the trader, I want a spaghetti chart where all coins start from the same point I choose, so that I can see which coins are relatively strong and which are weak. |
| US-4 | As the trader, I want to pick a long leg and a short leg and see them as a pair, so that I can judge the pair instead of two separate coins. |
| US-5 | As the trader, I want trading activity and supporting evidence next to each leg, so that my choice of legs rests on more than the price line. |
| US-6 | As the trader, I want a detailed altcoin headline feed that updates on its own every few minutes, so that I see news for my coins without searching. |
| US-7 | As the trader, I want each upcoming unlock shown against circulating supply, fully diluted supply and trading volume, so that I can judge its size in context. |
| US-8 | As the trader, I want to know what the evidence says about price behaviour before unlocks, so that I do not act on a rule that was never tested. |
| US-9 | As the trader, I want other supply evidence (large holders, staking, exchange balances, negative news), so that I can look for selling or buying beyond unlocks. |
| US-10 | As the trader, I want one clean timeline of unlocks and other catalysts across many coins, so that I can see what is coming for each leg. |
| US-11 | As the trader, I want market-timing context (trend, breadth, volume, speed of the tape, timeframe), so that I can decide when and on which timeframe to trade pairs. |
| US-12 | As the trader, I want every number to carry its source, its date and an honest missing state, so that I never trade on an invented or silently empty value. |
| US-13 | As the trader, I asked for help choosing legs and timing. I want that request handled openly, so that it is neither quietly dropped nor answered with unvalidated advice. (Resolved 16-11-26: data now, suggestions later with stronger evidence.) |
| US-14 | As the trader, I want the ideas that are not yet proven kept on a visible list with what would prove them, so that they are not lost and not built by accident. |

### Traceability: what you asked for and where it is covered

| Your request | Covered by | Notes |
|---|---|---|
| A section named Pair Trading | US-1, AC-1 | The existing `/pairs` page is left untouched (default, not a question). |
| Reuse ALL coins passing the existing narrative top-100 filters, not an exchange-only substitute | US-2, AC-2, AC-3 | 74 coins on the 11 Nov 2026 snapshot. |
| Spaghetti chart with common selectable anchors for relative strength and weakness | US-3, AC-4, AC-5 | |
| Choose long and short legs with trading activity and supporting evidence | US-4, US-5, AC-6 to AC-9 | Choosing is yours; no computed pick is shown (owner decision 16-11-26). |
| Periodic detailed altcoin headline feed | US-6, AC-10 to AC-12 | Refresh every 5 minutes by default, adjustable. |
| Unlock size versus circulating supply, FDV and volume | US-7, AC-13, AC-14 | Each measure is named and shown separately. |
| Empirical pre-unlock timing | US-8, AC-13, AC-15, Background B3 | Studied; no threshold or lead time was validated. |
| Whales, staking declines, negative news and other evidence | US-9, AC-11, AC-16 | Shown as what was measured, never as "selling". |
| Clean multi-token catalyst and unlock timeline | US-10, AC-17 | |
| Market timing, volume, tape speed and timeframe context (video) | US-11, AC-18, Background B4 | Shown as numbers; no automatic timeframe choice was validated. |
| Recommendations for legs and timing | US-13, AC-19, resolved OQ-1, Research candidates | Owner decision 16-11-26: data only now; suggestions kept as a future feature that needs stronger evidence. |
| Free sources only | Constraints C-1, AC-20 | |
| No fabricated data; missing is not zero | US-12, AC-2, AC-5, AC-12, AC-13, AC-20 | |
| Price ratio is not portfolio profit and loss | AC-7 | |
| Existing site and the upcoming perp section are considerations, not required integration | Constraints C-9, Out Of Scope | |
| Speculative ideas kept, not dropped and not secretly required | US-14, "Research candidates" below | |

## What The User Wants (Behavioral Outcomes)

### 1. The section and its coins

1. A section named **Pair Trading** appears in the site navigation. The existing pairs page keeps its name, address and behaviour.
2. The section's coin list is exactly the list the narrative section treats as eligible: the top 100 by market value minus the owner's closed exclusion reasons. It shows how many coins that is and the date of the list. When the narrative list changes, this list changes with it.
3. A coin stays on the list even when no free exchange source has a market for it. Such a coin shows "no market data source" where prices or activity would be. It is never removed to make the list look complete.
4. Each coin's data from each source is attached by checked identity, not by ticker text alone. Where identity could not be confirmed, the coin shows "identity unverified" for that source and no data from it. Coins that were renamed or re-denominated are shown as one coin with the change marked. Markets quoted in thousands of units are shown in the same unit as the coin.
5. Coins can be filtered by narrative. Coins with no narrative are in an "Unassigned" group, not hidden.

### 2. Spaghetti chart (relative strength)

6. One chart draws a line per coin showing percent return since a shared starting point (the anchor). Every coin that has a price at the anchor reads 0% at the anchor. The only exception is a coin that started trading after the anchor (item 9).
7. You choose the anchor from a common set: start of today, start of this week, start of this month, a number of bars back, or a date and time you pick. You choose the timeframe of the bars.
8. You can switch between percent return measured in US dollars and percent return relative to BTC. Both are percentages; raw prices or dollar amounts are not plotted.
9. A coin that started trading after the anchor begins at 0% at its own first bar, not at the anchor. It is marked "started after anchor: own start date, not the same period as the other coins", and its start date is shown. Its figure is kept visibly apart from same-period comparisons in the list beside the chart. A coin with missing bars shows a break in its line. No line is filled in, carried forward or drawn at zero.
10. A list beside the chart shows each coin's percent return since the anchor as a sortable number. Coins that started after the anchor are listed separately with their own start date. The list carries no "leader", "laggard", "outperforming" or similar label.
11. You can show or hide coins and narratives; the chart states how many coins are drawn and how many are hidden or unavailable.

### 3. Pair workbench (long leg and short leg)

12. You pick one coin as the long leg and one as the short leg. The section shows the pair's ratio (long price divided by short price) over time, using only bars where both legs have a price. Where either leg has no price, the ratio line breaks and the missing time stays on the time axis at its real width; the bars on either side are never joined or moved together.
13. The section shows, as separate named figures since the anchor: the change in the ratio; the result of holding the two legs with a split you choose (default half and half) as fixed dollar amounts; and each leg's own change. It states that the ratio change is not the profit or loss of a position, and that the fixed-amount result is before fees, funding, borrowing costs and slippage.
14. For each leg and each exchange with a verified market, the section shows trading activity as numbers: traded volume, buyer-initiated and seller-initiated volume, open interest, funding rate and the gap between perpetual and spot price, where the source provides them. Exchanges are shown separately and never added together.
15. Beside the legs sits an evidence panel: the next unlocks for each leg, recent headlines tagged to each leg, other supply evidence, and each leg's narrative. Every item shows its source and date.
16. Context numbers for the pair are available: how the two legs have moved together, and how each moves relative to BTC, each with the time window and number of bars used. Too little history shows "not enough history", not a number.

### 4. Headline feed

17. A feed lists recent altcoin headlines with publisher, publication time, link and the coins each headline is about. It updates on its own every 5 minutes by default; you can change the interval. It shows when it last updated.
18. Exchange announcements (new listings, delistings, caution notices, deposit or withdrawal suspensions, token migrations) are a separate, clearly named lane with a neutral event type.
19. A headline is tagged to a coin only by a stated rule (for example the publisher's own tag, a ticker in brackets, or the full project name). The rule is visible. Coins whose names are ordinary words are tagged only under the stricter rules; otherwise the headline stays untagged. Nothing is tagged by guesswork. Before the feed counts as done, its tagging is checked against a hand-labelled sample of real headlines that includes every coin whose ticker or name is an ordinary word, and the measured accuracy is recorded.
20. The same story from several publishers appears once, with the earliest headline and a count of other sources. Round-up articles naming many coins are marked so they can be hidden.
21. The feed shows no sentiment, importance score or "bullish/bearish" mark, including scores supplied by a source. Negative news is visible through the neutral event types and your own reading of the headline.
22. Per coin, the feed distinguishes "no headlines in this period" (sources healthy, nothing matched), "cannot be collected for this coin" (name too ambiguous) and "source unavailable".

### 5. Unlock and supply evidence

23. For each coin with a schedule in the source, the section shows the next unlock: date, number of tokens, who receives them as labelled by the source, and the date of the schedule it came from.
24. Unlock size is shown under separately named measures: percent of circulating supply, percent of maximum supply (the same as percent of fully diluted value), dollar value at a dated price, and dollar value compared with average daily trading volume from a stated earlier period. A measure whose inputs are missing shows "unavailable". Measures are never blended or summed across coins.
25. Unlocks are shown by kind, kept apart: one-off releases on a date; step changes in a gradual release; and continuous emission, shown as a yearly rate, not as daily events. Treasury transfers that the source records as unlocks, and tokens that were re-locked, are labelled as such where the source or project says so.
26. A coin with no schedule in any free source shows "no unlock schedule in the source". That is a stated condition, listed by name, and never reads as "no unlocks".
27. From the day collection starts, the section keeps what the schedule said on each day. When an unlock is later moved, resized, added or removed, the timeline shows the change and its date. History from before collection started is labelled "reconstructed from the schedule as published on" its date.
28. The section shows no size threshold, no "days until price reacts" countdown, and no colour or wording implying an expected price move. What research found about price behaviour before unlocks is available as a dated research note with its limits stated (Background B3).
29. Other supply evidence is shown where a free source covers the coin, each named for what is measured: share of supply staked and any unstaking queue; balances of wallets an exchange has disclosed, per exchange; large transfers to or from labelled wallets; borrowing rate and availability; buyback or burn amounts with the source's own method text. None is called "selling" or "buying". Each shows which coins it covers.

### 6. Catalyst timeline

30. A timeline has time across and one row per coin that has an event in view, plus market-wide rows. Your two legs always have a row, even when empty, with the reason stated.
31. Event kinds are told apart by shape, not by red or green: unlock, exchange listing, delisting, governance vote (drawn as its open period), and market-wide dated events. Unlock size is drawn within fixed limits and its number is printed.
32. An event known only to the month or quarter is drawn as a span marked "date: month", never as an exact day. Announcement date, scheduled date and observed occurrence are distinguishable.
33. A plain date-ordered list shows the same events as the chart.
34. The timeline always states how many coins are shown, how many have a schedule but nothing in range, and how many have no schedule source. "No event in range" is claimed only for coins and dates the sources cover.

### 7. Market conditions (timing context)

35. A conditions panel shows, as numbers with dates: BTC against its long moving average on several timeframes; the share of the universe above its own long moving average; how spread out coin returns are; how closely coins move together; current volume and trade count against their own recent history (tape speed); and recent volatility.
36. The panel does not state that conditions are good or bad for pair trading, does not name a "state", and does not pick or suggest a timeframe. Changing the timeframe is your control.
37. Where trading cost matters for short timeframes, the panel can show typical move size per timeframe next to a stated fee, as numbers.

### 8. Honesty everywhere

38. Every figure shows its source and how old it is. Stale data is marked stale. A failed source shows "source unavailable since" with the last good data still shown and dated.
39. Nothing is invented, zero-filled, interpolated or carried forward to hide a gap.

### 9. Research candidates (kept, not committed)

These ideas came from your request or the research. They are **not** requirements of this SPEC and are **not** dropped. Each moves into a future SPEC only when its evidence requirement is met or you decide it.

| Candidate | Why it is not a requirement now | Evidence or decision needed |
|---|---|---|
| Computed long/short leg suggestions and timing suggestions | Owner decision 16-11-26: not shown now; conflicts with the data-not-verdicts rule and has no tested method | Stronger evidence (a tested method on the real universe), then a separate SPEC and a recorded owner decision on the data-not-verdicts rule |
| Unlock size threshold or pre-unlock lead time | Tested and not supported (Background B3) | About 12 months of schedules archived as they stood, then the same pre-registered test passes on events known in advance |
| Timeframe suggestion from tape speed | Tested and not supported (Background B4) | A walk-forward test that beats an unconditional choice, with costs |
| "Good conditions for pairs" indicator | Only a market-direction effect was found | Out-of-sample evidence on pair results, not on long-only results |
| Automatic detection of liquidation flushes and "who does not get bid" | Thresholds are proposals, not from any source; needs retained minute data | Calibration on recorded events; a liquidation source with known coverage |
| Team, investor, market-maker and airdrop wallet tracking | No free structured source | A hand-kept, owner-approved address list, or a free labelled source |
| Customer inflow and outflow per exchange for altcoins | No free dataset found | A verified free source |
| Saved pairs, thesis notes with deadlines, alerts, invalidation levels | Not requested; needs stored user input and a checking loop | Owner request |
| Beta-neutral sizing, rolling pair statistics, conditional up/down beta | Useful context; past averages only | Owner request; golden-value tests |
| Cross-asset pairs (coin versus stock) | Different trading hours need explicit date alignment | Owner request |
| Options expiries, macro calendar, mainnet upgrades, airdrops on the timeline | Extra sources, some unofficial or hand-kept | Per-source approval |
| Historical news archive | Rights and reliability not established | Per-source permission review |

## Flow / State Diagram

```
[open Pair Trading]
        |
        v
[universe loaded: N eligible coins, list dated]
        |                         \
        |                          \--(narrative list unavailable)--> [section says so; no substitute list]
        v
[spaghetti chart] --choose anchor / timeframe / USD or vs BTC--> [all lines 0% at anchor]
        |                |
        |                +--coin started after anchor--> [line starts late, marked]
        |                +--missing bars---------------> [line breaks, no fill]
        |                +--no market source-----------> [coin listed, "no market data source"]
        v
[pick long leg + short leg]
        |
        v
[pair workbench]
   |-- ratio chart (both legs priced only)
   |-- ratio change | fixed-amount result (before costs) | each leg   <- three separate labels
   |-- trading activity per leg, per exchange
   |-- evidence: unlocks | headlines | supply evidence | narrative
   |-- catalyst strip for the two legs
        |
        +--> [catalyst timeline: many coins, agenda list, coverage counts]
        +--> [headline feed: refreshes every 5 min (adjustable)]
        +--> [market conditions: numbers only]

Every value, everywhere:
   {source answered?} --no--> "source unavailable since <time>" + last good data, dated
        |yes
   {identity verified?} --no--> "identity unverified" (no data shown)
        |yes
   {value present?} --no--> named missing state (never 0, never filled)
        |yes
   {fresh?} --no--> shown, marked stale with its date
        |yes
   [value + source + date]

Recommendation request (owner decision 16-11-26):
   no computed pick or timing suggestion is shown; the idea stays on the research-candidate list until stronger evidence exists
```

## Acceptance Criteria (Testable Outcomes)

Strategy grounding (from the test context): **Fully-Automated** means API tests on an isolated store with hand-computed golden values and a write-then-read round trip, component tests, and a seeded browser end-to-end run whose seeder checks that every designed state is present. **Hybrid** means the same automated gates on recorded fixtures plus an owner-PC live probe of the real source, because provider shapes are only fixture-tested until probed and the end-to-end suite does not run in CI. **Agent-Probe** is not used as a sole proof for any criterion here.

- **AC-1:** The navigation shows a section named Pair Trading that opens; the existing pairs page still opens with its current name, address and content.
  proven by: pair-trading navigation scenario plus the existing pairs end-to-end scenarios passing unchanged
  strategy: Fully-Automated

- **AC-2:** The section's coin list equals the narrative section's eligible list for the same snapshot, coin for coin, and shows the count and list date. A coin with no market on any free source is present and reads "no market data source".
  proven by: universe-parity scenario (seeded list including one coin with no market; counts compared with the narrative eligible list)
  strategy: Fully-Automated

- **AC-3:** Data is attached to a coin only through a checked identity. A source whose identity is unconfirmed reads "identity unverified" and shows no figure. A renamed coin shows one continuous identity with the change marked, and a market quoted per thousand units shows the same price unit as the coin.
  proven by: identity-mapping scenario (fixture with a same-ticker different-asset market, a renamed ticker and a thousand-unit market)
  strategy: Hybrid (live identity matrix re-checked on the owner's PC)

- **AC-4:** With any offered anchor selected, every drawn coin that has a price at the anchor reads 0% at the anchor, and the percent return shown for a coin (in US dollars, and relative to BTC) matches a hand-computed value. Coins that started trading after the anchor are the stated exception and follow AC-5. The chart plots percent returns only, never raw prices or dollar amounts.
  proven by: spaghetti-anchor golden-value scenario (each anchor type, both return modes; values written to and read back from the store)
  strategy: Fully-Automated

- **AC-5:** A coin that began trading after the anchor reads 0% at its own first bar, is marked as having its own start date and as not covering the same period as the other coins, shows that start date, and is kept visibly apart from same-period figures in the list. A coin with missing bars shows a break; no value is filled, carried or shown as zero. The chart states how many coins are drawn, hidden and unavailable, and the narrative filter changes the drawn set accordingly.
  proven by: spaghetti-gaps-and-late-start scenario (seeded late-start coin with hand-computed own-baseline value and label, gapped coin, unavailable coin)
  strategy: Fully-Automated

- **AC-6:** After a long and a short leg are chosen, the ratio is shown only for bars where both legs have a price, and it matches a hand-computed value. A bar missing on either leg is a gap in the ratio: the line breaks, the missing time keeps its real width on the time axis, and the bars on either side are not joined or moved together.
  proven by: pair-ratio golden-value scenario (one leg gapped; the gap's start and end times and the unchanged axis positions of the neighbouring bars are asserted)
  strategy: Fully-Automated

- **AC-7:** The ratio change, the fixed-amount result for the chosen split and each leg's own change are shown as three separately labelled figures that match hand-computed values for a case where they differ. The fixed-amount figure is labelled "before fees, funding, borrowing and slippage", and the ratio is not labelled as profit or loss.
  proven by: ratio-versus-position-result golden-value scenario (half-and-half and an uneven split)
  strategy: Fully-Automated

- **AC-8:** Trading activity for each leg is shown per exchange, with the exchange named, and no figure is a sum across exchanges. A measure the source does not provide for that coin reads as a named missing state.
  proven by: per-venue-activity scenario (two exchanges with different values, one without the measure)
  strategy: Hybrid (real response shapes pinned by an opt-in live test on the owner's PC)

- **AC-9:** The evidence panel for the chosen legs shows, per leg, the next unlocks, tagged headlines, other supply evidence and narrative, each with source and date; a leg with nothing in a category shows that category's stated reason.
  proven by: leg-evidence-panel scenario (one leg fully covered, one leg with no schedule and no headlines)
  strategy: Fully-Automated

- **AC-10:** The headline feed shows new items without a page reload within the refresh interval, which is 5 minutes by default and can be changed; the time of the last update is shown.
  proven by: headline-refresh scenario (seeded new item appears after one interval; interval change takes effect)
  strategy: Fully-Automated

- **AC-11:** A headline is tagged to a coin only when a stated rule fires, and the rule is shown. A headline using an ordinary word that is also a coin name, with no supporting rule, stays untagged. On a hand-labelled sample of real headlines that includes every universe coin whose ticker or name is an ordinary word, no headline is wrongly tagged to such a coin, and the measured share of correct tags and of missed tags is recorded with the sample's date and size. The same story from several publishers appears once with a source count. No sentiment or importance mark appears, including one supplied by a source.
  proven by: headline-tagging-and-dedupe scenario (fixture titles: bracketed ticker, common-word false match, three-publisher duplicate, source-supplied score) plus the headline-matching-accuracy scenario (hand-labelled real-headline sample covering every ambiguous ticker and name; zero wrong tags on the ambiguous cases; accuracy figures recorded as evidence)
  strategy: Hybrid (automated check on the stored labelled sample; the owner confirms the labels once)

- **AC-12:** For a coin, the feed distinguishes "no headlines in this period", "cannot be collected for this coin" and "source unavailable", and an empty list is never shown without one of these.
  proven by: headline-missing-states scenario (one seeded coin per state)
  strategy: Fully-Automated

- **AC-13:** Each unlock shows its size under separately named measures (percent of circulating supply, percent of maximum supply, dollar value at a dated price, dollar value against earlier average daily volume) that match hand-computed values. A measure with a missing input reads "unavailable". No threshold, countdown-to-reaction or expected-move wording or colour appears.
  proven by: unlock-size-measures golden-value scenario (one event with all inputs, one with circulating supply missing) plus the no-verdict wording gate
  strategy: Fully-Automated

- **AC-14:** One-off releases, step changes in gradual release and continuous emission are shown as different kinds, with continuous emission as a yearly rate and not as events. Treasury transfers and re-locked tokens are labelled where the source or project states them. A coin without a schedule reads "no unlock schedule in the source" and is listed by name.
  proven by: unlock-kinds-and-coverage scenario (fixture schedule with each kind, a treasury-transfer row, a re-lock, and a coin absent from the source)
  strategy: Hybrid (current schedule shape checked by a live probe on the owner's PC)

- **AC-15:** When a later copy of a schedule moves, resizes, adds or removes an unlock, the timeline shows the change with its date and keeps the earlier value visible. Unlock history from before collection began is labelled as reconstructed with the schedule's date.
  proven by: schedule-revision scenario (two dated schedule copies that differ in all four ways)
  strategy: Fully-Automated

- **AC-16:** Staking share and queue, disclosed exchange-wallet balances per exchange, large labelled-wallet transfers, borrowing figures and buyback or burn amounts are each named for what is measured, show which coins they cover, and never use the words selling, buying, dumping or accumulation. A coin outside a measure's coverage reads as not covered, not zero.
  proven by: supply-evidence-labels scenario plus the no-verdict wording gate
  strategy: Hybrid (each source's real shape pinned by an opt-in live test on the owner's PC)

- **AC-17:** The timeline shows one row per coin with an event in view, always shows the two chosen legs, tells event kinds apart by shape, prints unlock size, draws a month-only date as a span marked as such, and shows the same events in a date-ordered list. It states the counts of coins shown, coins with a schedule but nothing in range, and coins with no schedule source.
  proven by: catalyst-timeline scenario (seeded events of each kind, a month-precision event, an empty leg, a coin with no schedule source)
  strategy: Fully-Automated

- **AC-18:** The conditions panel shows BTC against its long moving average per timeframe, breadth, dispersion, co-movement, relative volume, relative trade count and volatility as dated numbers that match hand-computed values, and contains no state name, no good/bad wording and no timeframe suggestion.
  proven by: market-conditions golden-value scenario plus the no-verdict wording gate
  strategy: Fully-Automated

- **AC-19:** Nowhere in the section, in what is shown or in the data behind it, is there a bullish/bearish call, a score, a ranking presented as advice, a computed long/short pick, a timing or timeframe suggestion, or a third-party verdict field. (Confirmed by the owner's OQ-1 decision of 16-11-26.)
  proven by: pair-trading no-verdict contract gate (extends the existing no-verdict checks to this section's data and wording)
  strategy: Fully-Automated

- **AC-20:** When any one source fails or goes stale, the section still opens, that source's area reads "source unavailable since" or "stale" with the last good data dated, other areas are unaffected, and no value is fabricated, zero-filled or interpolated.
  proven by: source-failure-and-staleness scenario (each source failed in turn in the seeded stack; stale timestamp case)
  strategy: Fully-Automated

## Out Of Scope

- Placing, routing or simulating orders; connecting to any trading account or pair-trading venue.
- Any change to the existing pairs page, its 18-coin list or its statistics.
- Any change to the narrative section's eligibility rules, the 30-coin screener limit, or the screener's own spaghetti chart.
- Building on, changing or depending on the perp trigger system. Reading its data is optional and decided later.
- Paid data, paid tiers, or sources that need bypassing a bot check.
- Sentiment scoring, importance scoring, or showing a source's own scores.
- Storing or showing full article text.
- Claiming that an unlock, transfer, exchange-balance change or unstaking is a sale.
- Backfilling history that the sources do not provide.
- Everything in the "Research candidates" table, until its evidence or decision exists.
- Public access, extra users, sign-in.

## Constraints

**From the owner**

- C-1. Free sources only. No paid feed or paid tier.
- C-2. The universe is every coin passing the existing narrative top-100 filters. An exchange-listed subset must not be used in its place.
- C-3. No source data is fabricated. Missing is a stated condition, never zero.
- C-4. A price ratio is not portfolio profit and loss; they are shown and named separately.
- C-5. The existing site and the perp trigger system are planning considerations, not required integrations.
- C-6. Full RIPER gates apply: SPEC, INNOVATE, PLAN, VALIDATE, and an explicit "ENTER EXECUTE MODE" before any build.

**From project rules**

- C-7. Data, not verdicts (decision D-2, north star non-goals): no bullish/bearish output, scoring, ranking as advice, or computed "outperforming" label. The owner confirmed on 16-11-26 that this section follows the rule: no computed picks or timing suggestions now. Any later exception is a new owner decision recorded in the decision log, as was done once for a single chart label (D-14).
- C-8. Numbers are never silently wrong (north star invariant 1): missing, partial, stale and insufficient data each show an explicit state.
- C-9. The section must keep working if the perp trigger system is absent or later removed. Shared pieces are changed only by adding, never by altering existing behaviour.
- C-10. Calculations are done once, on the server side, and only displayed in the browser (north star invariant 2). Free-tier limits are respected by caching and pacing (invariant 4).
- C-11. History that cannot be fetched again is archived as it arrives (invariant 5). This applies to unlock schedules as published each day, universe membership, and any activity series without history.
- C-12. A new external source is used only after it passes the existing per-source owner approval workflow. Documented public sources come first. Keyless access does not by itself establish permission to collect, keep or show the data. Bot checks are never bypassed (D-16).
- C-13. The 30-coin limit (D-3) belongs to the screener and is unchanged; this section's list is the eligible universe.
- C-14. Personal use only, reached over the private network (D-1).

**From research**

- C-15. No free source covers the whole universe for markets or unlocks (Background B1, B2). Partial coverage must be visible, coin by coin.
- C-16. Ticker text does not identify a coin. Identity, renames, re-denominations and thousand-unit markets need an explicit, checked mapping (Background B1).
- C-17. Published unlock schedules are revised after the fact and mix real vesting with recorded treasury transfers and re-locks (Background B3). Today's schedule is not what was known earlier.
- C-18. Exchange-disclosed wallet balances are not customer flows. Whale transfers, reserve changes and unstaking are not sales.
- C-19. No validated unlock threshold, pre-unlock lead time, profitable-conditions signal or tape-to-timeframe rule exists (Background B3, B4). None may be presented as established.
- C-20. Words reserved by other guards on the site (for example "aggressive", "passive", bullish/bearish-style labels) must not appear in this section; use "buyer-initiated / seller-initiated volume" and plain measure names.

## Open Questions

None.

**Resolved**

| ID | Question | Decided by | Date | Decision |
|---|---|---|---|---|
| OQ-1 | You asked for help choosing long and short legs and for timing and timeframe guidance. The site's rule is data, not verdicts (D-2), and research validated no method for either. May this section show computed picks or suggestions? Options were: A data only; B a narrow exception allowing unvalidated suggestions now; C data only now, suggestions later. | User (owner), interactive form | 16-11-26 | **Option C (evidence, then suggestions).** The section shows data only. Computed leg picks and timing or timeframe suggestions are kept as a future feature that needs stronger evidence, a separate SPEC and a recorded owner decision before anything is built. AC-19 stands as written. |

Defaults taken without asking, because they do not change the product materially: headline refresh every 5 minutes, adjustable; the existing pairs page untouched; sources added one at a time through the existing approval workflow; the perp trigger system not required.

## Background / Research Findings

Research ran 14 to 15 Nov 2026 in the same session. Session notes are not durable, so the facts that shaped this SPEC and their public references are repeated here. Two event studies used throwaway code outside the repository; their numbers are exploratory and no deployment threshold derives from them.

### B1. Universe, identity and coverage (VERIFIED, 15 Nov 2026)

- The narrative section's own eligibility function, run read-only on the universe snapshot dated 11 Nov 2026, gives 100 ranked coins and **74 eligible**. An earlier "99 of 100 on Binance" figure came from a different, pre-filtered sample and does not apply.
- Coverage of the 74 by free venue lists, identity confirmed through CoinGecko's exchange mapping: Binance spot 53; Binance USDT perpetual 57 (+2 by ticker only); Hyperliquid main perpetual list 54 (+1 by ticker only); Bybit USDT perpetual 63. No perpetual on any of the three: LEO, WBT, RAIN, HTX, BGB, GT, KCS, PI, NEXO, BDX, PEARL. No market on any of the four lists: LEO, WBT, RAIN, HTX, BGB, GT, KCS, PI, BDX, PEARL.
- Identity traps found: PUMP is listed on Bybit under a different symbol and its Binance perpetual is mapped by CoinGecko to a different asset; the old Binance spot LIT symbol is not Lighter; SHIB and PEPE perpetuals are quoted per 1000 units (read from symbol naming, contract size not checked, [INFERENCE]); renames with legacy symbols still present: TON to GRAM, MKR to SKY (a re-denomination), MATIC to POL, RNDR to RENDER. Seventeen coins have a second CoinGecko id form. No venue endpoint publishes a contract address, so contract-level venue identity is unverified for every coin.
- Six eligible coins have no narrative membership in the reviewed narrative file (M, ETHFI, BDX, DASH, PEARL, PYTH).
- Sources: https://api.coingecko.com/api/v3/coins/{id} , https://api.binance.com/api/v3/exchangeInfo , https://fapi.binance.com/fapi/v1/exchangeInfo , https://api.hyperliquid.xyz/info , https://api.bybit.com/v5/market/instruments-info , https://defillama-datasets.llama.fi/emissionsIndex .

### B2. Unlock schedule coverage (VERIFIED, 15 Nov 2026)

- The DefiLlama emissions index (372 entries) matches 44 of the 74 by CoinGecko id; 43 have a usable detail name; 41 have at least one event. Thirty coins have no entry (ETH, XRP, ZEC, XMR, LEO, ADA, XLM, BCH, SHIB, QNT, CRO, PEPE, OKB, BTW, WLFI, HTX, BGB, ETC, GT, KCS, RENDER, ALGO, PI, KAS, NIGHT, ATOM, NEXO, STX, BDX, DASH). Absent means "no schedule in the source", not "no unlocks". An entry with zero events (BTC, SKY) is also a stored condition.
- The detail name often differs from the coin id (for example ARB is `arbitrum-foundation`, SUI is `sui-foundation`) and must be read from the index, never guessed. An older ARB file under a guessed name was months stale while the correct one was fresh. A fresh file is still not proof the schedule is right.
- Only about 15 universe coins had a dated unlock in the following 120 days (47 events on 38 days, at most 3 on one day), so a row-per-coin timeline is readable. Computed size ranged from 0.05% to about 35% of circulating supply, so size cannot be drawn on a plain linear scale.
- Other free unlock sources: CoinMarketCap's unofficial listing returned only 99 rows; Tokenomist, CryptoRank and Messari are paid or blocked.

### B3. Unlock event study, version 2 (VERIFIED computation; exploratory)

- Design: hypotheses written before the first run; 235 accepted events (177 one-off releases) from 88 tokens, 2019 to Oct 2026; matched peer tokens on the same dates and same-token placebo windows; confidence intervals resampling tokens; discovery period before 2025, holdout 2025 to 2026.
- **No size threshold survived.** Rule: the 95% interval must exclude zero in both periods. For releases of at least 1% of schedule-unlocked supply over the 30 days before: discovery −3.2 points [−6.6, +0.1], holdout −4.4 [−11.3, −0.5]. Thresholds on maximum supply and on dollar value against earlier average volume also failed. A 44-cell exploratory scan produced two marginal hits, which is what chance gives.
- **No lead time survived.** The day a decline "began" was the same for unlock events and matched peers without unlocks (median −27 versus −30 days; difference +3 days [−8, +19.5]). Earlier "−36 / −7 day" figures describe ordinary altcoin paths, not unlocks.
- Description only: pooled, isolated releases of at least 1% sat about −3.7 points [−7.5, −1.0] below peers over 30 days, with the gap opening in roughly the last 3 days; the effect was concentrated in tokens under a year old (−10.2 [−21.9, −4.1], 40 events). For the site's own universe the sample was 13 tokens and every interval spanned zero.
- Recipient type showed no supported ordering; the most negative group was treasury and ecosystem, the opposite of a "team sells" story.
- **Schedules are revised.** Against an archived copy from 21 Aug 2024 (https://web.archive.org/web/20240821235542/https://api.llama.fi/emissions), only 49% of then-future discrete unlocks exist today with the same date (±3 days) and amount (±5%); 44% of today's listed past releases in that period had no counterpart then.
- Spot checks against project documents, 5 tokens: PYTH (https://docs.pyth.network/home/pyth-token/pyth-distribution) and SUI (https://blog.sui.io/token-release-schedule/) matched; ARB (https://docs.arbitrum.foundation/airdrop-eligibility-distribution) has a date-convention ambiguity and treasury outflows recorded as scheduled releases; ENA (https://docs.ethena.fi/ena/tokenomics) has its one-year release encoded as a 30-day ramp; ZRO (https://info.layerzero.foundation/introducing-zro-d39df554a9b7) shows retroactive changes and a re-locked tranche shown as an unlock.
- Limits: reconstructed schedules, not known-at-the-time; survivorship (tokens must have a live spot market today); "schedule-unlocked" supply is not tradeable float; free circulating-supply history reaches back only 365 days and that part of the study was not completed because of rate limits; unlocked is not sold.
- Consequence: schedules must be archived daily as published, because that history cannot be recovered later. After about 12 months the same test can be rerun on events that were scheduled before they happened.

### B4. Timing and tape study, version 2 (VERIFIED computation; exploratory)

- Design: all 923 Binance USDT perpetual symbols ever archived, including delisted ones (https://data.binance.vision/); point-in-time top 75 by volume; signal on a completed bar, fill at the next open; taker fee and actual funding included; expanding cut-offs; 91 tests per horizon with multiple-testing control; walk-forward checks.
- **Conditions did not predict pair-basket results out of sample.** Out-of-sample fit was at or below 0.017 everywhere. The only strong, stable effect was BTC's 30-day return predicting long-only altcoin returns, which is a market-direction effect, not a pair effect.
- **Tape speed did not predict the best timeframe.** No volume, trade-count or volatility band had a reliable difference at any timeframe (56 tests, smallest p 0.07). A rule choosing the timeframe by band never beat an unconditional choice. Bands switch hundreds of times a year, so they are not stable labels.
- Cost fact: on the 1-hour timeframe fees were about 26% of the median move and the simple rule lost every year; fees were 4 to 12% of the median move from 4 hours to 1 day.
- Limits: the universe was an exchange-volume proxy, not the 74 eligible coins; generic rules, not discretionary pairs; costs are a floor (fee rate not read from the primary page, no slippage); ticker renames treated as delist plus relist; about two market cycles.

### B5. Ratio versus position result (FROM-RESEARCH)

The ratio of two prices, a weighted geometric index, and the result of holding fixed dollar amounts are three different numbers. At half and half the geometric index is the square root of the ratio. With weights summing to one, the fixed-amount result is long weight times long return minus short weight times short return, before costs. A stop distance on the ratio is not the loss distance of the position.

### B6. Method source: the video series (FROM-RESEARCH, auto-captions)

- "How to Pair Trade in Every Market", https://www.youtube.com/watch?v=UOwcIsvEZEI ; also https://www.youtube.com/watch?v=YUD18KsaFlg and https://www.youtube.com/watch?v=DLz3YDAHNUk . Later episodes on risk and exits were not published as of 15 Nov 2026.
- What it prescribes and this SPEC turns into data: BTC against its 100-period moving average on several timeframes with volume at the crossing; slow tape means higher timeframes, fast tape means shorter trades (stated by the presenter, **not supported by B4**); a spaghetti chart from a shared start such as the start of the month, down to the 1-minute chart during liquidation events; three questions before a trade (shared driver, both legs liquid, why now); sizing by beta ("an average of the past, not a promise").
- The moving-average set is inferred from a TradingView script description (https://www.tradingview.com/script/a7ieNkfN-Pierre-crypt0-Medium-Long-Term-Trend-EMA), [INFERENCE]. Flush and retest thresholds in the research notes are proposals, not from the video.

### B7. Headlines (VERIFIED access, 15 Nov 2026; terms not read)

- Keyless and working: about a dozen publisher feeds (CoinDesk, Cointelegraph, The Block, Decrypt, Blockworks, The Defiant, Unchained, crypto.news, CryptoSlate, Crypto Briefing and others) and documented exchange announcement endpoints (Bybit https://api.bybit.com/v5/announcements/index , OKX https://www.okx.com/api/v5/support/announcements , KuCoin, Bitget, Bithumb). Binance and Upbit announcements were reachable only through undocumented site endpoints. Governance votes: https://hub.snapshot.org/graphql .
- Not free or not usable: CryptoPanic (paid), CryptoCompare and CoinDesk Data news (key, lifetime-capped), CoinGecko news (paid). The hosted cryptocurrency.cv service returned 3 items on its free tier; an audit of its code (commit 7f5b298, licence https://github.com/nirholas/cryptocurrency.cv/blob/7f5b298/LICENSE) found moving static unlock dates, old transfers shown as alerts, missing shown as zero, synthetic liquidation events and unsupported directional text. Its code must not be copied and its outputs are rejected.
- Tagging test on 566 live titles: matching bare tickers case-insensitively produced false matches ("hype", "stable") and missed every name-only mention; a rule ladder (source tag, bracketed ticker, cashtag, full name, case-sensitive ticker) tagged 250. Common-word names (Sky, Gram, Near, Stable, Midnight) need supporting context. Tagging accuracy has not yet been measured on a hand-labelled sample; that measurement is required acceptance evidence under AC-11.
- Individual publisher terms were not read; storing headline, short summary, link and time for private use is the normal reader pattern, [INFERENCE].

### B8. Other supply evidence (VERIFIED access, 15 Nov 2026)

- Most free per-coin evidence is exchange trading data: buyer- and seller-initiated volume, open interest, funding, perpetual-to-spot gap. Buyer- or seller-initiated volume describes executions on a named venue; open-interest and price combinations do not identify intent.
- Disclosed exchange-wallet balances per token exist daily since Nov 2022 (https://api.llama.fi/protocol/{exchange}); they cover only wallets the exchange disclosed, so a drop can be an internal move. No free customer inflow/outflow dataset for altcoins was found (Coin Metrics community covers BTC and ETH only; Santiment's free window ends 30 days ago; CryptoQuant, Glassnode, Dune, Arkham, Nansen and Whale Alert are paid or keyed).
- Staking totals and some queues are available from each chain's own public endpoint for about 15 chains; history must be recorded going forward except for ETH and Cardano.
- Margin borrowing rate and availability are public on Binance (undocumented), Bybit and OKX, with no history.
- "Holders revenue" figures are not uniformly executed buybacks; holdings are balances, not purchase flows.
- Team, investor, market-maker and airdrop wallet activity has no free structured source.

### B9. Existing site and the perp trigger system (planning considerations)

- The site already has: the eligible-universe and narrative-membership definitions; a spaghetti chart limited to the screener's coins and to "last N bars" rather than an anchor date; cointegration statistics on daily data for 18 coins; freshness and gap wording. It has no minute bars, no moving-average indicator, no rolling pair statistics, no per-coin perpetual activity, no unlocks, no headline feed.
- The perp trigger system covers BTC and ETH only, daily, and its collector is not live; it excludes liquidations and taker data. Both lanes would want the same Hyperliquid market snapshot, which is forward-only, so collection ownership should be agreed before either freezes, without making one depend on the other. The perp lane will add a guard against certain words site-wide (see C-20).
- The paused market-framework SPEC defines an owner-confirmed direction model; this section's conditions panel must not become a second classification system.

### B10. Source list considered (free; each still needs approval under C-12)

Prices and activity: Binance public archives and documented endpoints; Hyperliquid (https://hyperliquid.gitbook.io/hyperliquid-docs/for-developers/api; short minute-bar retention, forward-only open interest); Bybit documented history. Unlocks: DefiLlama emissions index and per-coin files. Headlines and catalysts: B7. Supply: B8. Public, free or keyless access does not establish permission to collect, keep or display.

### B11. Research still outstanding (carried to later phases, not blocking this SPEC)

Contract-level identity for venue markets; schedule cross-checks beyond five tokens; a point-in-time unlock sample (needs the daily archive); the timing study rerun on the real eligible universe; per-source terms review; agreement with the perp lane on shared collection. (Headline tagging accuracy is no longer on this list: it is required evidence under AC-11.)
