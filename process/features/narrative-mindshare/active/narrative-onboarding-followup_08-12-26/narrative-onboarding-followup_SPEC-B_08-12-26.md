# Narrative onboarding follow-up, slice B (zero-touch onboarding and pair activation): SPEC

- Feature: narrative-mindshare (with Pair Trading as a consumer)
- Task folder: `process/features/narrative-mindshare/active/narrative-onboarding-followup_08-12-26/` (slice B)
- Phase: SPEC (RIPER-5) for slice B of the follow-up. Requirements only; no approach chosen, no code.
- Date: 08-12-26. Version 1.1 (09-12-26): the owner's answers recorded; status READY.
- Risk tier: **RT3** (as the directive sets it, and confirmed: two systems share the change, membership rules change what two pages list, and a new write path reaches the Pair Trading registry).
- Depends on: slice A merged (the pass record, Trends as optional enrichment, `/status` content).
- Status: **READY** (09-12-26). The owner answered QB-1 to QB-6 (all option A) and accepted the research corrections CX-1 to CX-12 in the owner-decisions file of 09-12-26. The answers and the owner's guardrails are in Owner Decisions (OD-B11 to OD-B19), and Open Questions is "None". INNOVATE for slice B starts after slice A is merged, with the workflow strategy and a barrier that fixes the overlay contract first. This SPEC is frozen once that INNOVATE begins.
- Inputs: the owner's follow-up directive (08-12-26, 21:12 UTC; verbatim parts in B10); RESEARCH `narrative-onboarding-followup_RESEARCH_08-12-26.md` (same folder); the completed LLM onboarding SPEC and REPORT (07-12-26); the Pair Trading contracts (REF 5 rules 2 and 9 to 12, D-PT-4) as the code states them; the decision register.
- Skills used: vc-intent-clarify (directive into Owner Decisions; six owner questions), vc-context-discovery and vc-scout (RESEARCH N2 and N4), vc-plan-discovery (Decisions Handed To PLAN), vc-test-coverage-plan (RESEARCH Test Gap Analysis, Infra Improvement Suggestions, N6), vc-risk-evidence-pack (RESEARCH N7 and N8), vc-generate-spec (this contract), vc-agent-strategy-compare (Phase-End Recommendation Gate).
- Companions: SPEC-A (slice A, same folder); the program SPEC v2.1 holds slice C, including the collectors that will use the coin metadata this slice stores.

Layout note: the first sections are for the owner, in plain language. Engineer-facing detail is in `## Background / Research Findings` (B1 to B12). Ids in square brackets point into the RESEARCH.

---

## Summary

Today a new coin needs three hand steps before it is really part of the site: a repo edit when its class is unclear, a repo edit and a pull request before Pair Trading collects its prices, and patience while a strict 14-day streak restarts every time the coin slips to rank 101 [FL-1, FL-3, FL-7]. Meanwhile, in shadow mode, any coin that enters the top 100 shows up on both pages from its first day, before anyone has looked at it [FL-2].

This slice makes joining the universe a Telegram-only process. A coin enters probation when it reaches the top 100 and graduates when it has spent at least 11 of its last 14 days at rank 105 or better, never fell below 120, has been watched for at least 12 days and is at 105 or better on the day itself. While it is watched, the site prepares everything it can: its class, the exchange markets Pair Trading would use (checked with the reviewed identity rules), its DefiLlama slug and the contract and repository links CoinGecko lists, and the existing backfill sources start collecting. On graduation the owner gets one card with all of it and four buttons. One tap on Approve All writes every part in a single all-or-nothing step: the coin is placed on /narrative at the next page read and Pair Trading starts collecting its bars at the next sweep, within five minutes, without a file edit or a pull request. A coin that leaves the universe keeps its history, stops new price collection a day later and is named in the 08:00 digest. A daily point-in-time record keeps every coin's state for future backtests. When the four cutover gates pass, the bot says so and the owner switches the universe from shadow to enforce once.

## User Stories / Jobs To Be Done

1. **US-B1 Fair probation:** As the owner, I want a coin that hovers around rank 100 to be judged on most of its last two weeks, not on an unbroken streak, so emerging leaders join without weeks of delay while short pumps still do not.
2. **US-B2 One card, one tap:** As the owner, I want one Telegram card per new coin with its probation trace, class, narrative placement, proposed exchange markets and extra data, and one button that activates it everywhere, so onboarding takes a minute and no repo work.
3. **US-B3 My say on doubtful parts:** As the owner, I want to edit the narrative, approve the narrative without the exchange markets, or reject and exclude with a reason, so a doubtful part never blocks the rest and nothing wrong is applied.
4. **US-B4 Ready on day one:** As the owner, I want a coin's class, markets and data to be prepared while it is still on probation, so the card is complete and the coin's history is already there when it joins.
5. **US-B5 Clean exits:** As the owner, I want a coin that leaves to keep its history, stop new price collection after a grace day and be named once in the digest, so nothing disappears and nothing is collected for nothing.
6. **US-B6 One universe for both pages:** As the owner, I want /narrative and /pair-trading to list exactly the coins I approved, judged tradeable on the venues I use, so both pages agree and match the markets Pair Trading can collect.
7. **US-B7 Honest history:** As the owner, I want every day's universe kept exactly as it was, so later backtests never use today's list for past days.
8. **US-B8 Switch with evidence:** As the owner, I want the bot to tell me when the four gates have passed and which coins would leave, so I switch from shadow to enforce knowingly.

## What The User Wants (Behavioral Outcomes)

**What stays the same**
- Coins already placed and coins already in the committed Pair Trading registry keep their entries; anything the owner committed wins over anything the bot writes.
- Exit is still 7 consecutive days outside rank 120 for members (QB-1). A returning inactive coin starts probation again.
- The Pair Trading verification rules are the reviewed ones (QB-3); the six USD-quoted rows the owner rejected on 19-11-26 stay rejected.
- Until the owner flips the mode, the universe stays in shadow and both pages list what they list today.

**Probation**
- A coin is watched from its first day in the top 100 and graduates under the rolling rule. Worked examples: a coin that wobbles between 96 and 104 for 12 days joins on day 12 (today it would not join at all); a coin that spends 13 days in the top 100 and one day at 101 joins on day 12 (today day 28); an 8-day pump that fades never joins; a single day at 121 or a day out of the top 120 still has to leave the 14-day window first [GV-1 to GV-7].
- The shortest probation becomes 12 days instead of 14.
- While a coin is watched, the site refreshes its class (up to 3 tries a day when CoinGecko is busy), its proposed exchange markets, its DefiLlama slug and the contract and repository links CoinGecko lists, at most 5 coins a run; the existing backfill sources (Trends, Wikipedia pageviews, exchange volume, DefiLlama) collect it up to rank 120.

**The card**
- On graduation (and for already-joined coins that were never fully onboarded, QB-6) the owner gets one card with: symbol, name, CoinGecko id, the probation trace ("12 of 14 days at rank 105 or better, today #97"), 24-hour volume; the class (automatic, or buttons when unknown); the narrative placement with quotes from the evidence; each proposed exchange market with its rule and its price difference to CoinGecko's USD price; a warning when no market is on a venue Pair Trading collects; the DefiLlama slug, the contracts and repository marked "from CoinGecko, unverified"; and Wikipedia and Trends as "ok" or "skipped (optional)".
- **Approve All** writes the placement, the narrative history, the coin's metadata, the verified exchange markets and the optional Wikipedia and Trends parts in one step that either fully succeeds or changes nothing. /narrative shows the coin at its next read; Pair Trading collects its first 1-minute bars at its next sweep, within 5 minutes, and backfills afterwards.
- **Edit Narrative** opens the narrative picker and keeps the markets and metadata.
- **Approve Narrative Only** applies everything except the exchange markets; the coin's markets are proposed again later on their own card.
- **Reject / Exclude** asks for a reason (wrong class, not a real project, stable or wrapped, other); a class exclusion removes the coin from the universe without a repo edit.
- When the class is unknown, the card offers **Confirm normal** and **Exclude: stable / wrapped / commodity** first.

**Leaving and history**
- A member that becomes inactive keeps its stored bars within the retention (daily bars for good); Pair Trading stops collecting new bars 24 hours later (QB-2); the next 08:00 digest says "Left the universe (inactive): XYZ, stored bars kept". Collection resumes if the coin returns.
- A watched coin that falls away is recorded as dropped; nothing is deleted from the daily record.
- Every day one point-in-time record lists every coin's state (member, watching, inactive, excluded, dropped), rank, class and narrative memberships, with the data day and the time it was written; it is never changed or pruned.

**Tradeability and the switch**
- A coin counts as tradeable when Binance, Bybit or Hyperliquid lists it with volume, from daily lists written on the PC; a missing or stale list proves nothing, as today.
- `/status` shows each cutover gate as passed or not, with its evidence, and the coins that would leave Discovery under enforce. The bot never flips the mode itself (QB-5).

## Flow / State Diagram

### Coin ledger states (Mermaid)

```mermaid
stateDiagram-v2
    [*] --> watching: first snapshot at rank 100 or better
    watching --> member: last 14 snapshots - at least 11 at 105 or better, none above 120 or absent, span at least 12 days, today 105 or better
    watching --> dropped: outside rank 120 for 7 snapshots (recorded, then removed from the watch list)
    member --> inactive: outside the exit band for 7 consecutive snapshots
    inactive --> watching: back at rank 100 or better
    member --> excluded: owner excludes on Telegram
    watching --> excluded: owner excludes on Telegram
```

### Onboarding pipeline (Brussels time)

```
07:40  refresh: universe snapshot -> ledger advance (rolling rule) -> point-in-time record
              -> enrichment probe (<= 5 coins: class, pair markets by REF 5 rules, slug, CoinGecko links)
              -> daily venue lists (Binance, Bybit, Hyperliquid)
07:50  bot pass: graduates and backlog (QB-6) -> model placement -> one unified card each
08:00  delivery; digest lines (exits, stuck coins)
owner  [Approve All] -> one all-or-nothing write of placement, history narratives, coin metadata, pair identity, optional parts
       -> /narrative: next page read places the coin
       -> collector: next 1-minute sweep (<= 5 min) starts bars; backfill follows
```

### Card decisions

```
class unknown?      -> [Confirm normal] / [Exclude: stable | wrapped | commodity]
then
[Approve All]                  -> every part, one step
[Edit Narrative]               -> picker; markets and metadata kept
[Approve Narrative Only]       -> every part except pair markets; markets re-proposed later
[Reject / Exclude]             -> reason picker; class exclusion written to coin metadata
```

## Acceptance Criteria (Testable Outcomes)

Every criterion is proven by automated tests that fake every provider and Telegram, except the Hybrid end-to-end check. Scenario ids come from RESEARCH N6.

- **AC-B1 Rolling probation:** A watching coin becomes a member exactly when, over its last 14 snapshots, at least 11 are at rank 105 or better, none is above 120 or absent, the snapshots span at least 12 calendar days, and the current snapshot is at 105 or better. The golden vectors hold: GV-1 day 12, GV-2 day 12, GV-3 never, GV-4 day 14, GV-5 day 17, GV-6 day 19, GV-7 at the 11th snapshot. Advancing twice for the same snapshot day changes nothing.
  proven by: OT-16 `ledger-golden-vectors` (OI-4)
  strategy: Fully-Automated
- **AC-B2 Exit with history:** A member outside the exit band for 7 consecutive snapshots becomes inactive; a watched coin outside rank 120 for 7 snapshots leaves the watch list and is recorded as dropped; an inactive coin back in the top 100 restarts probation; no state change deletes history.
  proven by: OT-16 `ledger-golden-vectors` (exit cases), OT-24 `pit-record`
  strategy: Fully-Automated
- **AC-B3 Inactive coins stop collecting, keep history:** Pair Trading stops collecting new bars for a coin 24 hours after it becomes inactive, keeps its stored bars within the retention, resumes when it returns, and leaves the conversion references alone; the next 08:00 digest names each newly inactive coin once.
  proven by: OT-18 `collector-selection` (fake ledger, OI-8), OT-27 `exit-digest-line`
  strategy: Fully-Automated
- **AC-B4 Pair identity overlay reaches the collector:** Approved exchange markets written by the bot are read by the registry loader on its default path, merged under the committed registry (committed rows win for the same coin, source and market; the overlay only adds coins and rows), re-read when the file changes, ignored when the explicit registry path setting is used, and collected at the next sweep. The committed-registry test passes unchanged.
  proven by: OT-17 `identity-overlay-merge` (OI-5), OT-18 `collector-selection`
  strategy: Fully-Automated
- **AC-B5 Exchange markets proposed by the reviewed rules:** For each coin the enrichment probe proposes markets under the reviewed identity rules (spot: the venue lists it trading and CoinGecko's tickers name the same coin, base and quote; perps: the venue's index constituents and a venue-field multiplier; Hyperliquid: price consistency as a second venue), never takes a multiplier from the symbol's spelling, keeps the owner's recorded rejections, and records the evidence and read time; the price difference to CoinGecko's USD price is shown and does not decide verification (QB-3).
  proven by: OT-19 `probe-rules-on-fixtures`
  strategy: Fully-Automated
- **AC-B6 Unknown class goes to Telegram:** A coin whose class is still unknown at graduation is never skipped silently: its card offers Confirm normal and Exclude (stable, wrapped, commodity); the answer is stored in the coin metadata overlay; the class resolver reads it after the owner's repo lists and confirmed classes and before the automatic class.
  proven by: OT-22 `card-buttons` (class path), OT-31 `class-resolver-order`
  strategy: Fully-Automated
- **AC-B7 One complete card:** Each graduating coin gets one card with identity, probation trace, 24-hour volume, class, placement with quotes, proposed markets with rule and price difference, a warning when no proposed market is on an approved bar venue, the DefiLlama slug, CoinGecko-listed contracts and repository marked unverified, and the optional Wikipedia and Trends status. The text stays within Telegram's message limit and every button's callback data within 64 bytes. No verdict words appear.
  proven by: OT-20 `card-golden`, OA-01 `d2-wording-review`
  strategy: Fully-Automated
- **AC-B8 Approve All is one step:** Approve All writes placement, history narratives, coin metadata, pair identity and the optional parts in one all-or-nothing apply; a failure in any file restores every file and ends the record failed with one alert. After success /narrative lists the coin at its next read and the collector starts its 1-minute bars at its next sweep, within 5 minutes.
  proven by: OT-21 `approve-all-atomic` (failure injected per file), OT-17, OT-18
  strategy: Fully-Automated
- **AC-B9 The other buttons:** Edit Narrative opens the picker and keeps the proposed markets and metadata; Approve Narrative Only applies every part except the pair identity rows and queues the markets for a later card; Reject / Exclude stores one of the fixed reasons, and a class exclusion is written to the coin metadata overlay so the coin leaves Discovery's eligible list without a repo edit.
  proven by: OT-22 `card-buttons`
  strategy: Fully-Automated
- **AC-B10 Backlog cards:** Members that are not placed, or placed without any pair identity, get cards too (QB-6 A), after new graduates and within the shared daily cap, oldest first.
  proven by: OT-28 `backlog-eligibility`
  strategy: Fully-Automated
- **AC-B11 Three tradeability venues:** Tradeability reads daily venue lists for Binance, Bybit and Hyperliquid written on the PC; a coin is tradeable when any fresh list has it with volume above zero; a missing, failed, truncated or stale list proves nothing, as today; the existing caps on mass exclusion stay.
  proven by: OT-23 `tradeability-three-venues`
  strategy: Fully-Automated
- **AC-B12 Work while watching:** From a coin's first watching day the enrichment probe (at most 5 coins a run, watching coins first) refreshes class with up to 3 tries a day on rate limits, proposed markets, the DefiLlama slug and CoinGecko's contracts and repository links; the morning collection includes watching coins up to the exit band.
  proven by: OT-29 `enrichment-while-watching` (probe cap, retries, universe rows)
  strategy: Fully-Automated
- **AC-B13 Point-in-time universe record:** Each day's refresh writes one record with every coin's state (member, watching, inactive, excluded, dropped), rank, class and narrative memberships, the data day and the write time; a second write for the same day changes nothing; the records are never pruned.
  proven by: OT-24 `pit-record`
  strategy: Fully-Automated
- **AC-B14 Gate report:** `/status` reports each of the four cutover gates as passed or not with its evidence and lists the coins that would leave Discovery under enforce; the bot never changes the mode.
  proven by: OT-26 `gate-report`
  strategy: Fully-Automated
- **AC-B15 Enforce parity:** In enforce mode Discovery's eligible list equals the ledger's members that are normal and tradeable plus the owner's force-includes, and the Pair Trading list equals Discovery's eligible list, overlays included.
  proven by: OT-25 `enforce-parity`
  strategy: Fully-Automated
- **AC-B16 Approved-files contract:** The two new approved files have schema ids, are validated on read (a bad file falls back to the last valid copy with one alert), never override committed owner files, live under the approved root outside the checkout, and are isolated in every test by the existing override.
  proven by: OT-30 `approved-files-contract`, the guard suites
  strategy: Fully-Automated
- **AC-B17 Live end to end:** On the owner's PC one real graduating or requeued coin goes from card to Approve All to a placement on /narrative and first bars on /collection, with no file edit and no pull request; the owner records the times in the phase report.
  proven by: OH-03 `live-approve-all`, OH-04 `live-gate-report`
  strategy: Hybrid (real Telegram, real venues, the PC's data root)
- **AC-B18 Guards and pre-merge commands:** The guards pass (no network in tests, no raw atomic writes, approved root outside the checkout, no subprocess or the guarded word in the bot's modules, no collection on GitHub) and the pre-merge commands in B8 pass.
  proven by: the guard suites and the pre-merge commands; OA-02 `llm-module-wording-review`
  strategy: Fully-Automated

## In Scope (source changes for EXECUTE)

- `api/data/attention/coin_ledger.py`: rolling probation, dropped records, idempotence per snapshot day; `api/data/coin_onboarding.json` settings for the rule (11, 14, 105, 120, 12) with today's exit settings.
- `api/data/attention/coin_enrichment_probe.py` (new): class refresh, pair-market proposals through the identity probe's rules, DefiLlama slug, CoinGecko links; run by the 07:40 refresh.
- `api/data/attention/coingecko_attention.py`: `fetch_coin_detail` keeps `platforms` and the repository links.
- `api/scripts/refresh_attention.py`: universe rows include watching coins up to the exit band; runs the probe, the venue list writers and the point-in-time record.
- `api/data/attention/coin_class.py`: the overlay step in the resolve order.
- `api/data/attention/tradeable_markets.py`: three tracked venues; new list writers for Binance and Bybit (and Hyperliquid from the same identity hosts).
- `api/data/attention/llm_onboarding_overlay.py`: two new approved files in the fixed apply order, schemas, validation.
- `api/data/attention/llm_onboarding_telegram.py`, `llm_onboarding_run.py`, `llm_onboarding_store.py`: the unified card, new actions, class buttons, backlog eligibility, gate report in `/status`, digest lines.
- `api/data/pair_trading/identity.py`: overlay merge on the default path.
- `api/data/pair_trading/collector.py`: skip coins inactive for more than 24 hours.
- `api/scripts/pair_trading_identity_probe.py`: its proposal rules exposed for the enrichment probe without changing their results.
- `api/data/attention/universe_store.py` or a new module: the point-in-time record.
- `api/analytics/attention/discovery.py`, `universe_classes.py`: read the coin metadata overlay's exclusions; enforce parity.
- Tests listed in B8.

## Out Of Scope

- The fast track and the rank-120 radar entry (the directive keeps both off until a later phase).
- DEX contract verification through DexScreener, the Electric Capital repository match, the entity matcher and its ambiguity profile: slice C (program SPEC v2.1, B17); this slice stores CoinGecko's values as unverified.
- Approving `hyperliquid-perp` bars or building its fetcher (QB-4 A).
- Any change to the committed Pair Trading registry file or its review process.
- Flipping the universe mode (one-time owner step, QB-5 A).
- The DefiLlama bulk snapshots (slice C).
- Any web page change beyond what the pages already read.

## Constraints

- **Owner mandate** (B10) and every slice A constraint: D-1, D-2, D-24, D-36, D-37; invariants #1 and #4; the zero-Git overlay contract; no live provider call from tests; no secret in files or logs; no subprocess or guarded word in the bot's modules; no raw atomic writes.
- **D-25** stays: top 100 with reasoned exclusions, 11 narratives, multi-membership, the 3-coin minimum.
- **Pair Trading**: the section's list is exactly Discovery's eligible list (pair-trading D-1); verification follows REF 5 (rules 2, 9, 10, 11, 12); the owner's recorded rejections stay; retention follows D-PT-4; every host is checked against `sources.json` before a request.
- **Owner files win**: committed `identity.json`, `coin_onboarding.json`, the narratives file and the class lists override the overlays for the same key.
- **Callback format** stays `nl:<action>:<id>:<nonce>[:<arg>]` within 64 bytes, with allowlist, nonce and expiry checks.
- **Budgets**: the enrichment probe stays within CoinGecko's Demo limits and the venues' documented weights; at most 5 coins a run.
- The golden vectors GV-1 to GV-7 (B3) and every pre-merge command in B8 are mandatory. INNOVATE and PLAN may add to them; they may never drop or weaken them (OD-B18).

## Owner Decisions

**From the 08-12-26 directive (owner intent; supersessions noted):**
- **OD-B1 Mandate** (verbatim in B10).
- **OD-B2 Rolling probation**: 11 of the last 14 snapshots at rank 105 or better, none above 120, a span of at least 12 days, today at 105 or better. This supersedes D-31's "14 consecutive top-100 days" entry rule; D-31's exit rule (7 days outside 120) stays.
- **OD-B3 Work starts on day one of probation**: class, markets and metadata are prepared while a coin is watched.
- **OD-B4 Two new PC-local approved files** (pair identity, coin metadata), all-or-nothing, owner files win, tests isolated.
- **OD-B5 One unified card** with Approve All, Edit Narrative, Approve Narrative Only (skip pair markets), Reject / Exclude, and class buttons when the class is unknown.
- **OD-B6 Tradeability venues are Binance, Bybit and Hyperliquid.** This supersedes the 26-10-26 rule (Binance and Hyperliquid).
  Amendment A-VEN-1 (21-12-26, owner card "Include all, show where to trade" and "pair trading will use the coins
  that enter the universe, all the same rules"): a coin with no market on the tracked venues is no longer excluded.
  It stays in the universe (Narrative and Pair Trading alike), tagged `not_listed` with `listed_on` naming the
  tracked venues that list it; the page shows "not on your exchanges". `universe_rules.not_tradeable` (owner config)
  still excludes. SOFID, EURC and EURCV join the stablecoin class and JAAA the tokenized-fund class, so the class
  filter, not the venue rule, keeps them out. BDX stays in (passes the Step O class filter v2, owner 21-12-26).
- **OD-B7 The pair identity overlay is how onboarded coins get their markets.** The probe still only proposes; the owner approves on the card; the bot writes the overlay and never the committed registry. This extends Pair Trading's O-10 (probe in proposal-only mode, executor writes once after review) with a Telegram review path for new coins.
- **OD-B8 Four cutover gates** before shadow becomes enforce.
- **OD-B9 Point-in-time universe record**, started in this slice because history cannot be rebuilt later.
- **OD-B10 Inactive coins**: history kept, new collection stopped after a 24-hour grace, one digest line.

**From the owner's answers (09-12-26), all option A:**
- **OD-B11 Exit band 120 for every member (QB-1)**: a member leaves after 7 consecutive days outside rank 120, as today. Revisit only if the point-in-time record later shows too much churn.
- **OD-B12 Pair collection for inactive coins (QB-2)**: new bar collection stops 24 hours after a coin turns inactive, for every universe coin; conversion references are excluded. Stored bars stay within the D-PT-4 retention (daily bars are kept for good), and collection resumes on its own when the coin returns.
- **OD-B13 Market verification (QB-3)**: the reviewed REF 5 rules decide (venue listing plus CoinGecko's ticker mapping for spot, the venue's index constituents or multiplier for perps, price consistency for Hyperliquid). The card shows the difference to CoinGecko's USD price as information only, never as a condition.
- **OD-B14 `hyperliquid-perp` stays pending (QB-4)**: no bar fetcher exists, so it stays pending in `sources.json` (still pending on main 8b406b9, checked 09-12-26). Hyperliquid stays a tradeability and verification venue; its bar fetcher can be a separate Pair Trading slice later.
- **OD-B15 The owner flips shadow to enforce once (QB-5)**: after the bot reports all four cutover gates passed and lists the exact coins that would leave Discovery under enforce, the owner edits the onboarding settings file (`coin_onboarding.json`) once. This is the one-time setup step the mandate allows; the bot never flips the mode.
- **OD-B16 Backlog cards (QB-6)**: members with no placement, or with a placement but no pair identity, get unified cards after new graduates, sharing the daily cap of 3, oldest first.

**Also from the owner's answers (09-12-26):**
- **OD-B17 Research corrections accepted**: all corrections CX-1 to CX-12 of the follow-up RESEARCH (N3), so every difference from the directive listed in B12 is an owner decision.
- **OD-B18 Golden vectors and pre-merge gates stay intact**: GV-1 to GV-7 (B3) and every pre-merge command in B8 stay as written. PLAN may add tests; it may not remove or weaken one.
- **OD-B19 Order and strategy**: INNOVATE for this slice starts after slice A is merged, as a workflow (about 10 agents) with a barrier that fixes the overlay contract before the parts fan out; sonnet everywhere except EXECUTE (opus).

**Standing decisions that bind this slice:** D-1, D-2, D-24, D-25, D-31 (exit part), D-36, D-37; LLM-D-1, LLM-D-4, LLM-D-8; Pair Trading D-1 (one list), D-PT-4 (retention), REF 5 rules, the 19-11-26 rejection of USD-quoted rows.

## Decisions Handed To PLAN

- **PL-B1 Ledger entry**: a `recent` list of (snapshot date, rank or absent), at most 14 entries, a rule version and the last advanced date; existing entries are seeded from the 14 stored universe snapshots (the snapshot store keeps exactly 14) so the new rule applies from the first day.
- **PL-B2 Where the probe runs**: in the 07:40 refresh, which already loads the CoinGecko Demo key; it writes proposals under the data root; the bot only reads them.
- **PL-B3 Pair identity overlay shape**: registry-shaped coin entries with market rows (`status: verified`, method, evidence, `checked_at`, proposal id), built with the probe's `apply_approved` logic; `alt_ids` and lineage stay committed-only.
- **PL-B4 Merge point**: inside the registry loader's default path, cached on the (mtime_ns, size) of both files, validated by the existing registry validation.
- **PL-B5 DEX contracts**: recommended no new host in this slice; the card shows CoinGecko's contracts as unverified and slice C verifies them. Alternative: one DexScreener token call per coin (at most 5 a day) in this slice.
- **PL-B6 Action codes** for the new buttons (one or two letters each) and a byte-budget test.
- **PL-B7 Venue lists**: written once a day by the refresh from the identity hosts, in the format the tradeability reader documents; Binance spot and USD-M, Bybit spot and linear, Hyperliquid perps.
- **PL-B8 Point-in-time format**: parquet through the atomic parquet helper, one file per data day, first write wins, never pruned.
- **PL-B9 Collector hook**: the collector reads the ledger read-only at each sweep to skip coins inactive for more than 24 hours.
- **PL-B10 Daily cap**: new graduates first, then backlog cards, sharing the existing cap of 3.
- **PL-B11 Gate evaluator**: computed in the bot pass; shown in `/status` and as a weekly digest line until the mode is enforce.
- **PL-B12 Class retries**: a setting for tries per day on rate limits, default 3.
- **PL-B13 Universe rows**: rank 1 to 100 plus watching and member coins up to the exit band.

## Open Questions

None. QB-1 to QB-6 were answered on 09-12-26 (all option A) and are recorded as OD-B11 to OD-B16.

## Background / Research Findings

### B1. Current system (verified 08-12-26, read-only)

- Ledger states watching, member and inactive; entry after `probation_days` (14) consecutive top-100 snapshots; a watching coin outside the band for `exit_days` (7) is deleted; a member becomes inactive; an inactive coin back in the top 100 restarts as watching [REPO `coin_ledger.py:11-12`, `:35-38`, `:103-150`]. Settings: shadow mode, probation 14, exit band 120, exit days 7 [REPO `coin_onboarding.json`].
- Ledger gating applies only in enforce [REPO `discovery.py:447`; `universe_classes.py:116`]; the Pair Trading list is Discovery's eligible list [REPO `pair_trading/universe.py:1-5`].
- Class: owner lists, then confirmed classes from the committed settings, then automatic from CoinGecko categories; empty or failed categories give unknown [REPO `coin_class.py`]; the refresh retries unknown coins, watching first, up to a per-run cap [REPO `refresh_attention.py:536-566`].
- Tradeability: Binance and Hyperliquid tracked; no Binance list stored yet; stale after 2 days [REPO `tradeable_markets.py:1-60`].
- Overlays: six approved files written all-or-nothing in a fixed order with sha256 checks and restore; read with (mtime_ns, size) caching and fallback to the last valid copy [REPO `llm_onboarding_overlay.py:35`, `:206`, `:355`].
- Pair registry: the committed file or the explicit path, no merge [REPO `identity.py:12-13`, `:75-81`]; collector: every registry coin with a verified current row on an approved source with a fetcher, re-read each sweep [REPO `collector.py:143-157`]; sweeps every 5, 15 and 60 minutes and daily at 00:05 UTC [REPO `:50-51`]; retention 31 days (1m), 90 days (15m), 730 days (1h), daily kept [REPO `bar_store.py:49-50`].
- Identity probe v2: reads venue instruments, CoinGecko tickers and prices behind the host gate; writes proposals only; `differences` and `apply_approved` exist; owner rejections recorded [REPO `pair_trading_identity_probe.py:1-35`, `:700-760`].
- Sources: bars approved for `binance-spot` and `bybit-spot`; `binance-usdm`, `bybit-linear` and `hyperliquid-perp` pending; identity hosts approved for collect [REPO `sources.json`].

### B2. Functional requirements

| Id | Requirement | Grounding | AC |
|---|---|---|---|
| FR-B1 | Rolling probation over the last 14 snapshots with the four conditions; idempotent per snapshot day. Amendment A-CAND-1 (21-12-26, owner: "a coin that get in top 100, from that first day on the system should classify it, start collecting data on it, so when it actually gets enough days to enter the universe it has enough data"): a coin enters the ledger as `watching` on its first day at rank <= `exit_band_rank` (120), not only at rank <= 100, so every candidate is classified, placed and collected live from that day; the join rule is unchanged and scoring, ranking and the page still show members only. The daily run takes universe and ledger first. TikTok (one Monid call per coin, 45 a day) keeps to rank 1-100 | FL-1, OD-B2, GV-1 to GV-7 | AC-B1 |
| FR-B2 | Exit as today; dropped watching coins recorded | N4.2 | AC-B2 |
| FR-B3 | Collector skips coins inactive for more than 24 hours; references untouched; digest line | Key Fact 9, OD-B10 | AC-B3 |
| FR-B4 | Pair identity overlay merged under the committed registry on the default path | FL-7, OD-B7 | AC-B4 |
| FR-B5 | Enrichment probe proposes markets with the REF 5 rules and records evidence; price difference informational | CX-3, QB-3 | AC-B5 |
| FR-B6 | Unknown class answered on the card; overlay step in the class resolver | FL-3 | AC-B6 |
| FR-B7 | Unified card content and limits | OD-B5, N4.5 | AC-B7 |
| FR-B8 | Approve All in one all-or-nothing apply including pair identity and coin metadata | OD-B4 | AC-B8 |
| FR-B9 | Edit, narrative-only and reject or exclude paths | OD-B5 | AC-B9 |
| FR-B10 | Backlog eligibility | QB-6 | AC-B10 |
| FR-B11 | Three tracked venues and daily list writers | FL-5, CX-4, OD-B6 | AC-B11 |
| FR-B12 | Enrichment while watching; collection rows include watching coins up to the band | FL-4, FL-8, OD-B3 | AC-B12 |
| FR-B13 | Point-in-time universe record | FL-8, OD-B9 | AC-B13 |
| FR-B14 | Gate evaluator and report; no automatic mode change | N4.6, QB-5 | AC-B14 |
| FR-B15 | Enforce parity across Discovery and Pair Trading with overlays | FL-2 | AC-B15 |
| FR-B16 | Schemas, validation and precedence for the two new files | OD-B4 | AC-B16 |

### B3. Rolling probation: golden vectors

From RESEARCH N4.1 [MATH], one snapshot a day from 01-12-26 unless stated.

| Id | Ranks, day 1 onwards | Today's rule | Rolling rule |
|---|---|---|---|
| GV-1 | 99, 101, 98, 103, 100, 97, 102, 99, 104, 98, 101, 96, 99, 97 | never within 14 days | member on day 12 |
| GV-2 | 90 for 13 days, 101 on day 14, then 90 | day 28 | day 12 |
| GV-3 | 80, 70, 65, 72, 90, 110, 130, absent | never | never |
| GV-4 | 100, 106, 99, 108, 98, 97, 112, 96, 95, 94, 93, 92, 91, 90 | never within 14 days | day 14 |
| GV-5 | 90, 90, 121, then 90 | day 17 | day 17 |
| GV-6 | 90 x4, absent on day 5, then 90 | day 19 | day 19 |
| GV-7 | 95 on days 1-6 and 9-14, none on days 7-8 | 14th snapshot (day 16) | 11th snapshot (day 13) |

### B4. The two approved files (requirement level; final shapes in PLAN)

| | Pair identity | Coin metadata |
|---|---|---|
| Schema id | `llm-approved-pair-identity-v1` | `llm-approved-coin-metadata-v1` |
| Content | coin id, symbol, market rows (source id, market, quote, multiplier, status verified, method, evidence, checked_at, proposal id) | coin id, symbol, class confirmation or exclusion with reason, DefiLlama slug, contracts and repository (each with origin and verified flag), decided by, decided at |
| Written by | Approve All | Approve All, class buttons, Reject / Exclude |
| Read by | the registry loader (default path only) | the class resolver, Discovery's onboarding view and class exclusions, later the slice C collectors |
| Precedence | committed registry rows win; overlay adds only | committed classes and lists win; overlay adds only |

### B5. Card (example of the required content; wording in PLAN)

```
New coin: XYZ (Xyz Protocol) - coingecko xyz-protocol
Probation: 12 of 14 days at rank 105 or better - today #97 - 24h volume $41.2M
Class: normal (automatic)
Narrative: AI Agents (primary), DePIN (secondary)
  "verbatim evidence quote of at least 20 characters"
Pair markets (proposed):
  binance-spot XYZUSDT - rule 2 - +0.09% vs CoinGecko
  bybit-spot XYZUSDT - rule 2 - +0.12% vs CoinGecko
  hyperliquid-perp XYZ - rule 10 - +0.06% vs CoinGecko (no bars collected on this venue)
Data: DefiLlama xyz-protocol - contracts from CoinGecko, unverified: ethereum 0x12..ab - repo from CoinGecko, unverified
Wikipedia: ok (Xyz Protocol) - Trends: skipped (optional)
[Approve All] [Edit Narrative]
[Approve Narrative Only] [Reject / Exclude]
```

### B6. Point-in-time record (requirement level)

One row per coin per data day: data day, written at (UTC), coin id, symbol, rank (or absent), state (member, watching, inactive, excluded, dropped), class, narrative ids, probation trace (count at 105 or better in the window, window span), tradeable venues. First write wins; never pruned; written after the ledger advance.

### B7. Failure modes

| Failure | Behaviour |
|---|---|
| A probe host refuses or rate-limits | that coin's markets stay unproposed; the card says so; retried next run |
| CoinGecko is busy | class retried up to 3 times a day; unknown at graduation goes to the class buttons |
| An approved file is corrupt | the last valid copy is used; one alert; Approve All refuses to write until the file is valid again |
| The collector cannot read the ledger | it keeps collecting every registry coin (fail toward keeping data) and reports the read failure |
| Venue lists missing or stale | tradeability is unknown, as today; no coin is excluded on a missing list |
| Approve All fails part-way | every file restored; record failed; one alert; `/requeue` retries |

### B8. Test grounding and pre-merge commands

Rewritten: `test_thirteen_days_then_drop_stays_watching_and_resets`, `test_drop_and_return_restarts_the_count`, `test_watching_coin_is_removed_after_exit_days_outside_the_band` (adds the dropped record). Unchanged and green: `test_committed_registry_is_the_owner_reviewed_probe_proposal`. Extended: the universe parity test (enforce and overlays), the tradeability and universe-classes tests, the overlay tests, the Telegram tests. New: OT-16 to OT-31.

```powershell
uv run --project api --frozen python -m pytest api/tests/data/attention api/tests/analytics/attention api/tests/analytics/narrative api/tests/pair_trading api/tests/scripts api/tests/data/test_telegram_notifier.py -q
uv run --project api --frozen python -m pytest api/tests/tooling_guards/test_freshness_coverage_guards.py api/tests/tooling_guards/test_no_github_data_jobs.py api/tests/deploy/test_deploy_config_shape.py api/tests/deploy/test_deploy_r12_guards_shape.py api/tests/deploy/test_llm_deploy_shape.py -q
pnpm --filter web test -- lib/__tests__/freshness-coverage-guard.test.ts
pnpm --filter web build:islands
pnpm --filter web exec tsc --noEmit
```

### B9. Traceability

| Finding | Requirement | Criterion | Scenario |
|---|---|---|---|
| FL-1, GV-1 to GV-7 | FR-B1 | AC-B1 | OT-16 |
| N4.2 | FR-B2 | AC-B2 | OT-16, OT-24 |
| Key Fact 9 | FR-B3 | AC-B3 | OT-18, OT-27 |
| FL-7 | FR-B4, FR-B8 | AC-B4, AC-B8 | OT-17, OT-18, OT-21 |
| CX-3 | FR-B5 | AC-B5 | OT-19 |
| FL-3 | FR-B6 | AC-B6 | OT-22, OT-31 |
| N4.5 | FR-B7, FR-B9 | AC-B7, AC-B9 | OT-20, OT-22, OA-01 |
| QB-6 | FR-B10 | AC-B10 | OT-28 |
| FL-5, CX-4 | FR-B11 | AC-B11 | OT-23 |
| FL-4, FL-8 | FR-B12 | AC-B12 | OT-29 |
| FL-8 | FR-B13 | AC-B13 | OT-24 |
| N4.6 | FR-B14 | AC-B14 | OT-26 |
| FL-2 | FR-B15 | AC-B15 | OT-25 |
| OD-B4 | FR-B16 | AC-B16 | OT-30 |
| live behaviour | all | AC-B17 | OH-03, OH-04 |
| guards | all | AC-B18 | guard suites, OA-02 |

### B10. Owner intent (verbatim, 08-12-26)

- Mandate: "All recurring human decisions happen exclusively inside the Telegram bot channel (`mysite-narrative-bot`). Outside one-time setup, there must be zero manual JSON edits, zero manual Git PRs to activate newly onboarded coins in /narrative or /pair-trading, and zero silent stuck states."
- Slice B as the directive states it: "Hysteresis probation (`11-of-14 <= 105`, `min_span >= 12d`) unit-tested on boundary climbers & 8d hype fades." "PC-local `pair_identity.json` & `coin_metadata.json` overlays hot-reload atomically (owner repo files win; `ROOT_OVERRIDE` isolated in tests)." "Single Telegram card bundles Narrative + Class (incl. `unknown` override) + Price-Verified Pair Trading markets (`binance`/`bybit`/`hyperliquid`) + `$0` enrichments; 1 tap on `[Approve All]` activates `/narrative` + `mysite-pair-collector` with zero Git edits." "Flip `coin_onboarding.json` to `\"mode\": \"enforce\"` once all 4 cutover gates pass."

### B11. Risks carried into PLAN

OK-6 (the shorter minimum probation), OK-7 (an overlay merge bug), OK-8 (a half-applied approval), OK-9 (a market approved on a bad price), OK-10 (coins leaving at the enforce flip), OK-11 (stopping collection for coins the owner still wants), OK-15 (card length). Details: RESEARCH N7.

### B12. Change log

- **v1 (08-12-26)**: first SPEC for slice B. Differences from the directive, each with its reason: activation timing is "next page read and next 1-minute sweep (within 5 minutes)", not "within 60 seconds" (CX-1); history is kept within the owner's retention (CX-2); verification stays on the reviewed rules with the CoinGecko price shown (CX-3, QB-3); daily venue lists are added because no Binance or Bybit list exists (CX-4); the collector, not `/collection`, is where gate 3 is proven (CX-5); DEX and repository verification, the entity matcher and the fast track move to slice C or later; the point-in-time record moves forward into this slice (OD-B9).
- **v1.1 (09-12-26)**: the owner's answers. QB-1 to QB-6 answered (all option A) and recorded as OD-B11 to OD-B16; CX-1 to CX-12 accepted (OD-B17); the golden vectors and pre-merge gates guardrail (OD-B18), with a matching constraint; the order and strategy (OD-B19); Status READY; Open Questions "None". No acceptance criterion changed (still 18). Baseline check: main moved from 47fd27d to 8b406b9 (Pair Trading PRs #271 and #273). `sources.json` gained `bybit-margin` and `coingecko-treasury` (approved) and `okx-margin` (rejected), and the budget ledger now grants freed slots in arrival order. None of this changes a requirement here, and `hyperliquid-perp` is still pending. PLAN re-reads the Pair Trading files at its own baseline.

---

## Phase-End Recommendation Gate (vc-agent-strategy-compare)

- **SPEC status**: all sections present; no open questions; **READY** (09-12-26). INNOVATE starts once slice A is merged.
- **Next step (approved by the owner, 09-12-26)**: slice A ships first; then INNOVATE for slice B with the workflow strategy below (option C).
- **Score**: 6/7. Signals: S1 multi-package (attention and Pair Trading), S2 public surfaces on two pages, S3 several viable directions (ledger storage, merge point, collector hook, card layout), S4 a two-system change with a cutover, S6 the Telegram write path and keys in the blast radius, S7 more than 5 files. Not present: S5 a phase program.

| Option | What | Agent count | Fit |
|---|---|---|---|
| A Sequential | One INNOVATE agent, then one agent per phase step | about 7 | One context must hold the ledger, the overlays, the card and Pair Trading; it strains. |
| B Parallel subagents | Three INNOVATE agents: ledger and record; overlays and Pair Trading; card and Telegram | 3 + merge | Fast, but all three depend on the overlay contract and could assume different ones. |
| **C Workflow (recommended)** | A pipeline: INNOVATE fans out over the three parts with a barrier that fixes the overlay contract first, then PLAN, PVL, an owner gate, EXECUTE (opus), EVL, UP and review | about 10 | The barrier removes B's risk; the owner gate fits the RT3 tier. |
| D Agent team | Specialists with a lead | 4 x 2 rounds = 8 | Live coordination adds cost; the barrier already serialises the shared contract. |

```
Score: 6/7 (S1, S2, S3, S4, S6, S7)
Recommended strategy: Workflow with a barrier on the overlay contract
Agent count: about 10 (3 INNOVATE + barrier, PLAN, PVL, EXECUTE, EVL, UP, review)
Model: sonnet everywhere except EXECUTE (opus)
Cost guard: not triggered (under 30 agents)
Rationale: three coupled parts share one contract; fan out after the contract is fixed.
```

## SPEC Gaps (inner-loop reference)

> **Convention note, not part of the SPEC body.** This SPEC is frozen once INNOVATE begins. When an inner-loop phase finds a gap against it, the phase report records the gap under its own `## SPEC Gaps` heading with a backlog note, and the loop continues. UPDATE PROCESS scores each acceptance criterion at closeout; an unmet criterion becomes a backlog note.
