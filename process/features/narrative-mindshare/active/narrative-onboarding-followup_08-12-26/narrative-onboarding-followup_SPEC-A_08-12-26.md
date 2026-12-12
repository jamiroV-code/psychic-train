# Narrative onboarding follow-up, slice A (live fixes): SPEC

- Feature: narrative-mindshare
- Task folder: `process/features/narrative-mindshare/active/narrative-onboarding-followup_08-12-26/` (slice A)
- Phase: SPEC (RIPER-5) for slice A of the follow-up. Requirements only; no approach chosen, no code.
- Date: 08-12-26. Version 1.1 (09-12-26): the owner's answers recorded; status READY.
- Risk tier: **RT2** (as the directive sets it, and confirmed: the bot, its validators and one supervisor job; no new public route, no new secret, no new host).
- Status: **READY** (09-12-26). The owner answered QA-1 (option A) and accepted the research corrections CX-1 to CX-12 in the owner-decisions file of 09-12-26. The answers and the owner's guardrails are in Owner Decisions (OD-A8 to OD-A12), and Open Questions is "None". INNOVATE for slice A starts now with the sequential strategy. From here this SPEC is frozen: an inner-loop phase that finds a gap records it under `## SPEC Gaps`.
- Inputs: the owner's follow-up directive (08-12-26, 21:12 UTC; mandate verbatim in B10); RESEARCH `narrative-onboarding-followup_RESEARCH_08-12-26.md` (same folder), checked against main 47fd27d read-only; the completed LLM onboarding SPEC, PLAN and REPORT (07-12-26); the decision register.
- Skills used: vc-intent-clarify (mandate and invariants into Owner Decisions; one owner question), vc-context-discovery and vc-scout (RESEARCH N0 and N1), vc-plan-discovery (Decisions Handed To PLAN), vc-test-coverage-plan (RESEARCH Test Gap Analysis, Infra Improvement Suggestions, N6), vc-risk-evidence-pack (RESEARCH N7 and N8), vc-generate-spec (this contract), vc-agent-strategy-compare (Phase-End Recommendation Gate).
- Companions: SPEC-B (slice B, same folder) builds on this slice. The program SPEC v2.1 (`narrative-zero-cost-pipeline_SPEC_08-12-26.md`) holds slice C.

Layout note: the first sections are for the owner, in plain language. Engineer-facing detail (functional requirements, the skip-key map, the answer classes, golden cases, failure modes, test grounding, traceability) is in `## Background / Research Findings` (B1 to B12). Ids in square brackets point into the RESEARCH: RC root causes, C claims, FL flaws, CX corrections, OT, OH and OA scenarios, OI test infrastructure, OK risks, OP owner probes, OW web sources.

---

## Summary

The research found why new coins stall before they reach Telegram, and why nothing says so. Three causes work together. First, the Google Trends check can never confirm a new coin: it compares the wrong kind of verdict, so every proposal for a coin that is not already in the owner's Trends file is held for a week and then parked with a request for a hand edit [RC-1]. Second, the daily pass runs just after midnight on the previous day's coin list, seven hours before the 07:40 refresh writes today's [RC-3]. Third, the bot's own log lines are thrown away and its pass record cannot say which rule skipped which coin [RC-4, RC-5]. Separately, the venue job behind Discovery's exchange volume has been in a warning since 06-12, most likely because it squeezes every venue's pause to 0.25 s while Kraken asks for about a second [RC-2], and its warning never says which venue failed.

This slice fixes all of that without changing what the pages show. Trends and Wikipedia become optional extras that never hold a coin back. The Wikipedia check uses the coin's name and accepts proper redirects. The daily pass runs after today's coin list exists and records every skip. The bot keeps its own log. `/status` and the 08:00 digest say what happened. Coins stuck since 07-12 come back on their own. The venue job paces each venue properly, connects over IPv4, names the failing venue, remembers answers that cannot change today, and retries a single coin tomorrow instead of every hour.

## User Stories / Jobs To Be Done

1. **US-A1 See why:** As the owner, I want every daily pass to record what it checked and why each coin was skipped, so a day without cards is explained in Telegram instead of on the PC.
2. **US-A2 No silent stalls:** As the owner, I want optional checks (Trends, Wikipedia) never to hold a coin back, so every eligible coin reaches me as a card.
3. **US-A3 Recover from Telegram:** As the owner, I want to see stuck coins and requeue them from Telegram, so I never need a remote desktop session to unblock the bot.
4. **US-A4 Honest venue health:** As the owner, I want the venue job to name the venue and the coins that failed, and to stop hammering venues, so its warning means something and clears when the cause is gone.
5. **US-A5 Today's list:** As the owner, I want the pass to use today's coin list, so a coin that graduates this morning is proposed this morning.

## What The User Wants (Behavioral Outcomes)

**What stays the same**
- /narrative and /pair-trading show the same numbers for the same data. The proposal card and its buttons are unchanged (slice B redesigns them).
- Google Trends keeps D-30: one approved keyword per coin, the 23 ambiguous coins need the owner's approved term or topic, nothing is batched.
- Quiet hours (23:00 to 07:00 Brussels) and the 08:00 delivery stay. Committed owner files still win over anything the bot writes. The LLM budgets (20 calls, 9,000 neurons, 3 coins a day) stay.

**The daily pass**
- Each Brussels day the pass runs once today's coin list is written, normally right after the 07:40 refresh. If the list is still missing at the fallback time (recommended 09:00), the pass runs on the newest list and says the list was stale.
- Each pass leaves a record and one log line: whether it ran, how many coins it checked, created, sent and held, and for each candidate the rule that skipped it.
- A pass that crashes is recorded with the error type, alerts once, and is tried again at most once later that day; it never repeats on every loop.

**Telegram**
- `/status` shows in one message: mode and pause, last pass time and outcome, the most frequent skip reasons with counts, coins that are held, need naming or failed with their reason, the venue job's health per venue, how many coins are members, watching and inactive, and LLM calls and neurons used today.
- The 08:00 digest has one line when the last pass created nothing and at least one coin is stuck, with the count and the main reason; no line otherwise.
- `/requeue <SYMBOL>` closes the coin's open record and the coin comes back at the next pass. `/pause` and `/resume` work as today.

**Trends and Wikipedia**
- A proposal whose Trends name is not confirmed is delivered anyway; the card marks the Trends part "unconfirmed (optional)" and approving applies everything except that name. A confirmed name is applied as today.
- Coins held or waiting for naming since 07-12 are re-proposed automatically, at most 3 a day, oldest first.
- A coin's Wikipedia article is accepted under a disambiguated title or through a redirect when it really is the coin's crypto article; a coin without one shows "no article". Nothing waits for a hand edit.

**Venue job**
- After each run a status file and the /system reason name each venue's counts and up to five sample errors (coin and reason), for example "kraken: 3 failed".
- Kraken gets at least 1 second between calls and every venue keeps its own pause; connections use IPv4.
- Answers that cannot change today (not listed, no protocol, empty) are remembered for the day. A single coin's failure is retried at the next daily run; a whole venue's failure is retried with the usual back-off.
- BTC and DOGE are asked from Kraken under Kraken's own names, so they are no longer reported as not listed.

## Flow / State Diagram

### Daily timeline (Brussels time)

```
00:40 UTC  venue job (supervisor dataset attention_discovery)
           per venue: paced calls over IPv4 -> counts + samples -> status file
           coin-level failure -> next attempt at the next daily slot
           venue-level outage -> supervisor back-off (60 s doubling, max 1 h)
07:40      attention refresh writes today's universe snapshot and coin ledger
07:50      narrative bot daily pass (waits for today's ledger; fallback 09:00 -> ledger_stale)
           sweep -> definitions -> keywords -> coins
           every branch -> one skip key -> pass record + one log line
08:00      quiet-hours queue delivered; supervisor digest adds one line if nothing was created and a coin is stuck
any time   /status, /requeue <SYMBOL>, /pause, /resume
```

### Coin record states after slice A (Mermaid)

```mermaid
stateDiagram-v2
    [*] --> proposed: model answer passes validation
    [*] --> invalid: answer fails validation
    proposed --> sent: delivered (08:00 in quiet hours)
    sent --> approved: Approve (or pick)
    sent --> rejected: Reject
    sent --> expired: no decision in 7 days
    approved --> applied: overlay write succeeds
    approved --> failed: apply error (one alert)
    held --> proposed: one-time migration (Trends no longer holds)
    needs_naming --> proposed: one-time migration
    sent --> requeued: /requeue
    failed --> requeued: /requeue
    rejected --> requeued: /requeue
    expired --> requeued: /requeue
    requeued --> [*]: coin eligible again at the next pass
```

### Trends part of a proposal

```
answer has a Trends name
  owner file already names the coin -> "owner" (part dropped, as today)
  static checks fail (D-30 rules)   -> "unconfirmed (optional)": shown, not applied
  selector confirms (use-term/topic)-> "confirmed": applied on approval
  anything else                     -> "unconfirmed (optional)": shown, not applied
no state holds the record
```

## Acceptance Criteria (Testable Outcomes)

Every criterion is proven by automated tests that fake every provider and Telegram, except the two Hybrid checks on the owner's PC. No automated test reaches a provider. Scenario ids come from RESEARCH N6; B8 maps them to the existing test files.

- **AC-A1 Pass record with a key per branch:** Every daily pass writes one record with the Brussels day, start and end time, the run outcome (ran, mode off, paused, no provider, ledger not ready, ledger stale, error), counts (checked, created, sent, queued, held, invalid) and one entry per candidate (symbol, outcome, skip key, short detail). Every branch of the pass maps to exactly one named key (the map in B3); a newly added branch without a key fails the build.
  proven by: OT-01 `skip-branch-map` (each branch forced once), OT-02 `branch-map-guard` (a fixture with a silent skip fails)
  strategy: Fully-Automated
- **AC-A2 The bot's own log:** The bot process writes its log lines to its own rotating file on the PC, separate from the launcher's file, with secrets and LLM keys redacted, and one summary line per pass. The launcher line that starts the bot is unchanged. Tests never write to the real file.
  proven by: OT-03 `bot-log-file` (temporary folder, rotation settings, a fake key redacted, one line per pass)
  strategy: Fully-Automated
- **AC-A3 `/status` explains the day:** `/status` answers with mode and pause, last pass time and outcome, the top skip keys with counts, held, needs-naming and failed coins with their reasons, the venue job's per-venue health from AC-A10, member, watching and inactive counts, and today's LLM calls and neurons. It changes nothing.
  proven by: OT-04 `status-content` (Telegram fake; read-only check on the stores)
  strategy: Fully-Automated
- **AC-A4 Digest line:** When the last pass created nothing and at least one candidate is stuck (blocked, held, needs naming or failed), the 08:00 digest carries exactly one line with the stuck count and the most frequent reason; otherwise it carries none.
  proven by: OT-05 `digest-stuck-line` (both cases)
  strategy: Fully-Automated
- **AC-A5 Trends never holds a coin:** A coin proposal is never held or blocked because of its Trends name. An unconfirmed name is delivered marked "unconfirmed (optional)" and is not applied on approval; a confirmed name is applied; a coin the owner's keyword file already names keeps the owner's entry; the D-30 static checks and the ambiguous-coin rule are unchanged.
  proven by: OT-06 `trends-optional` (realistic campaign fixture, OI-1)
  strategy: Fully-Automated
- **AC-A6 Trends confirmation uses the real verdicts:** Confirmation reads the owner's campaign records as they are actually stored and applies the same selection rule the keyword tooling uses, so a name that tooling would mark use-term or use-topic confirms, and an interest verdict such as "ok" alone does not. Names already approved through the bot's own overlay count as decided.
  proven by: OT-06 `trends-optional` (stored vocabulary: ok, too-little-interest, quiet-then-surge, outcomes with suffixes)
  strategy: Fully-Automated
- **AC-A7 Stuck records come back:** Records left in held or needs-naming are moved back to proposed once, by the first pass after the change, without an owner command; they are delivered under the daily cap, oldest first; afterwards no record is in either state, and no new record can enter them.
  proven by: OT-07 `stuck-records-migration`
  strategy: Fully-Automated
- **AC-A8 Wikipedia never blocks, and finds the right article:** Neither the bot's check nor the 07:40 resolver ever holds a coin or waits for a hand edit because of Wikipedia. Both use the coin's name (not the proposed title), ignore a trailing parenthetical when looking for the name in the first sentence, and accept a redirect whose target is a standard article with crypto terms, the coin's name or symbol in its first sentence, and a title no other coin holds. Golden cases: "Aptos (blockchain)" whose first sentence reads "Aptos is a ..." passes; a redirect to a crypto article passes; a disambiguation page and a non-crypto article fail with their reason; a missing article records "no article".
  proven by: OT-08 `wikipedia-golden` (recorded page fixtures; the bot check and the resolver agree)
  strategy: Fully-Automated
- **AC-A9 Wikimedia calls are polite and honest:** Page summaries and pageview reads go through one shared pacer, one call at a time, at least 0.5 s apart, with the identifying User-Agent; a 429 or 503 waits for Retry-After (capped) before its limited retries; an hourly call cap is a setting; a 200 answer without the expected shape reads "unavailable", never "no article" and never 0.
  proven by: OT-09 `wikimedia-pacing` (fake clock and transport)
  strategy: Fully-Automated
- **AC-A10 The venue warning names the venue:** After every run of the venue job, a status file lists per venue the written, ok, skipped, fact and failed counts and up to five sample errors (coin and reason, redacted), and the job's reason on /system names each failing venue with its count.
  proven by: OT-10 `venue-status-file` (scripted venues, OI-2)
  strategy: Fully-Automated
- **AC-A11 Venues get their own pacing, over IPv4:** The job never pauses less than a venue's declared pace (Kraken at least 1 s, Binance and Coinbase as declared, DefiLlama as declared) and opens its connections over IPv4.
  proven by: OT-11 `venue-pacing-ipv4` (recorded sleeps, transport address)
  strategy: Fully-Automated
- **AC-A12 Remembered facts, daily coin retries:** A not-listed, no-protocol or empty answer is remembered for the UTC day and not fetched again that day. A run whose only failures are single coins ends in a warning that names them and sets the next attempt to the next daily slot, so it does not retry every hour; a venue where every coin fails is unavailable and keeps the usual back-off; a clean run is current.
  proven by: OT-12 `fact-memory-and-retry` (adapter plus supervisor, fake clock)
  strategy: Fully-Automated
- **AC-A13 Every venue answer has a class:** Each venue's answers fall into one of: data, not listed, rate limited, blocked, server error, network error, with the table in B4; Kraken's "Unknown asset pair" is not listed, its rate-limit errors are rate limited; Binance 400 with the invalid-symbol code is not listed, 429 and 418 stop that venue for the run, 451 is blocked; Coinbase 404 is not listed and 400 is a named failure; BTC and DOGE are asked from Kraken under XBT and XDG.
  proven by: OT-13 `venue-answer-classes` (table-driven)
  strategy: Fully-Automated
- **AC-A14 The pass runs on today's list, once:** The pass starts only after today's coin ledger is written; at the fallback time it runs on the newest ledger and records "ledger stale"; it runs at most once per Brussels day plus at most one retry after an error, across midnight and both daylight-saving changes.
  proven by: OT-14 `pass-timing` (Brussels clock fixture, OI-7)
  strategy: Fully-Automated
- **AC-A15 Live check on the owner's PC:** After deploy, the owner sends `/status` and sees the new fields; the bot's log file holds a pass line; the venue job reads current or names a venue; the first 08:00 delivery brings the re-proposed coins. The owner records the four results in the phase report.
  proven by: OH-01 `live-status-and-log`, OH-02 `first-delivery-after-migration`
  strategy: Hybrid (real Telegram chat, real venues and the PC's data root)
- **AC-A16 Guards and pre-merge commands:** The repo's guards pass unchanged: no network in tests, no raw atomic writes, the approved root outside the checkout, no subprocess or the guarded word in the bot's modules, the launcher line pinned; and the pre-merge commands in B8 pass.
  proven by: the guard suites and the pre-merge commands; OA-02 `llm-module-wording-review`
  strategy: Fully-Automated
- **AC-A17 Requeue closes the record:** `/requeue <SYMBOL>` moves the coin's open record (failed, rejected, expired, held or needs naming) to a closed "requeued" state with the time, so no later sweep alerts on it, and the coin is proposed at the next pass if it is still eligible; `/status` lists it as queued.
  proven by: OT-15 `requeue-closes-record`
  strategy: Fully-Automated

## In Scope (source changes for EXECUTE)

- `api/data/attention/llm_onboarding_run.py`: pass record with skip keys and per-candidate entries; Trends never holds; one-time migration of held and needs-naming records; requeue closing; ledger readiness.
- `api/data/attention/llm_onboarding_bot.py`: Python log file through the existing service-logging helper; pass timing (after today's ledger, fallback time, one retry after an error); Trends confirmation through the selection rule.
- `api/data/attention/llm_onboarding_validate.py`: V6 states without hold; V7 uses the coin's name.
- `api/data/attention/llm_onboarding_store.py`: the `requeued` closed state; held and needs-naming no longer entered.
- `api/data/attention/llm_onboarding_telegram.py`: `/status` content; `/requeue` closing; card text for the optional Trends part.
- `api/data/attention/onboarding_resolver.py`: name and redirect rules; no owner wait.
- `api/data/attention/onboarding_sources.py`, `api/data/attention/wikipedia.py`: shared pacer at 0.5 s, Retry-After, shape checks, hourly cap setting.
- `api/data/supervisor_adapters.py` (`run_attention_discovery` only): IPv4 transport, venue pacing, status file, venue-named reason, next attempt for coin-level failures.
- `api/data/spot_volume_refresh.py`, `api/data/attention/spot_volume.py`, `api/data/attention/defillama.py`: answer classes, Kraken names, fact memory, per-venue counts and samples.
- `api/data/telegram_notifier.py`: the digest line, read from the pass record.
- Settings: `api/data/llm_onboarding.json` gains the fallback time and the hourly Wikimedia cap; no mode change.
- Tests listed in B8, rewritten or added; the guard suites unchanged.

## Out Of Scope

- DefiLlama bulk snapshots (QA-1 A: slice C).
- The unified card, new buttons, class buttons, the two new overlays, rolling probation, tradeability venues, pair identity (slice B).
- Any page or web build change.
- Replacing pytrends or the Trends collector; any change to the 07:40 Trends source.
- Wikimedia authentication (OAuth 2.0 token).
- The launcher script (`deploy/start-narrative-bot.ps1`) and its deploy-shape pin.
- New venues or new hosts.
- Moving the venue job's schedule.

## Constraints

- **Owner mandate** (B10): recurring human decisions happen only in the narrative bot's Telegram chat; zero manual JSON edits and zero pull requests to activate onboarded coins; zero silent stuck states.
- **D-1** solo use on the owner's Windows PC over Tailscale. **D-2** show data, not verdicts: `/status`, the digest line and the card show counts, states and reasons, never a verdict or confidence badge. **D-24** frozen records untouched. **D-30** Trends rules. **D-36** no collection on GitHub. **D-37** never work in the live checkout.
- **Invariant #1**: missing, partial, stale or blocked inputs show an explicit state (`unavailable`, `stale`, `no-article`, a named skip key), never 0 or a blank.
- **Invariant #4**: $0 a month; no new paid or keyed source.
- **Zero-Git overlay contract** (FR-13, FR-22 of the LLM onboarding SPEC): the bot writes only atomic PC-local files under the approved root; committed owner files win; tests isolate the root with the existing override.
- No live provider call from any test; every `test_llm_*` module applies `deny_network`.
- No secret in files, commits, prompts or logs; the new log file redacts keys.
- No subprocess, and no use of the word the guard forbids, in `llm_*` modules (guard `find_llm_subprocess_or_git`) [CX-10].
- No raw `os.replace(` or `.to_parquet(` outside the cache module; use the atomic helpers.
- The launcher line `& $config.UvPath @botArgs` stays as pinned; no stderr redirect in PowerShell under `Stop` (the PR #269 trap) [RC-4].
- The existing all-or-nothing apply and its file order stay as they are.
- The branch-map guard (OI-3), the Wikipedia golden cases W-1 to W-7, the venue answer classes in B4 and every pre-merge command in B8 are mandatory. INNOVATE and PLAN may add to them; they may never drop or weaken them (OD-A10, OD-A11).

## Owner Decisions

**From the 08-12-26 directive (owner intent; supersessions noted):**
- **OD-A1 Mandate** (verbatim in B10).
- **OD-A2 Trends is optional enrichment**: an unconfirmed name never holds a coin; it is shown and not applied. This supersedes LLM-D-6's 7-day hold and the needs-naming alert of 07-12-26.
- **OD-A3 Wikipedia is optional enrichment everywhere** (bot check and resolver); a missing article is an explicit "no article".
- **OD-A4 Wikimedia pacing at 0.5 s**, one call at a time, with an identifying User-Agent.
- **OD-A5 The venue job uses IPv4** and writes a per-venue status file; its reason names the failing venue.
- **OD-A6 Operator commands** `/status`, `/requeue`, `/pause`, `/resume` are the recovery path; no RDP or SSH.
- **OD-A7 Schedule**: the bot's daily pass at 07:50 Brussels, after the 07:40 refresh; cards delivered at 08:00.

**From the owner's answers (09-12-26):**
- **OD-A8 DefiLlama bulk snapshots stay in slice C (QA-1, option A)**: slice C adds them as new metrics next to the existing per-coin series. This slice fixes the per-coin path's pacing, IPv4 transport and failure handling, so the series keeps its rule never to switch source halfway and keeps its backfill. The tier stays RT2.
- **OD-A9 Research corrections accepted**: the owner accepted all corrections CX-1 to CX-12 of the follow-up RESEARCH (N3), so every difference from the directive listed in B12 is an owner decision, not an open point.
- **OD-A10 The branch-map guard stays (OI-3)**: the guard that reads the daily pass's source and fails the build when a `continue` or an early `return` in a pass stage has no skip key (AC-A1, FR-A2, OT-02) may not be dropped or weakened in INNOVATE or PLAN. Silent skips must become mechanically impossible.
- **OD-A11 Golden cases and pre-merge gates stay intact**: the Wikipedia golden cases W-1 to W-7 (B5), the answer classes (B4) and every pre-merge command in B8 (the pytest suites, the guard suites, the web chart guard test, the islands build and the type check) stay as written. PLAN may add tests; it may not remove or weaken one.
- **OD-A12 Order and strategy**: INNOVATE for this slice starts at once with the sequential strategy (about 7 agents: sonnet for design and review, opus for EXECUTE) and does not wait for the optional probes OP-2 and OP-4. INNOVATE for slice B starts after this slice is merged.

**Standing decisions that bind this slice:** D-1, D-2, D-24, D-30, D-36, D-37; LLM-D-1 (the bot writes PC-local overlays and never commits); LLM-D-4 (modes off, shadow, live); LLM-D-8 (reject reasons picker).

## Decisions Handed To PLAN

Engineering choices, not owner questions. PLAN decides each one, records the choice, and keeps the recommendation unless evidence says otherwise.

- **PL-A1 Log file**: reuse the service-logging helper with the overlay's log folder (`<approved root>/log/narrative-bot.log`), adding the LLM key redaction to its filter. Alternative: the helper's default folder (`<data root>/logs/`). Either way the launcher's own file stays separate [C-1.1b].
- **PL-A2 Pass record**: `state/last_daily_pass.json` under the approved root, written with the atomic JSON helper; also append each pass to a small history (recommended: the last 30 passes) so `/status` can show yesterday too.
- **PL-A3 Skip-key names**: the B3 map, using the directive's names where they fit (`already_placed`, `attempted_today`, `blocking_<state>`); `budget_capped` is split into `coin:daily_cap` and `stop:<reason>`.
- **PL-A4 Trends confirmation contract**: a function that takes the stored campaign records for a coin and returns confirmed or unconfirmed using the selection rule (`trends_select`); PLAN checks the outcome-suffix handling and whether the Trends client's retry option is used anywhere (C-1.4b).
- **PL-A5 Migration**: a one-time transition run by the first pass, recorded in each record's history with actor "system" and reason "Trends no longer holds".
- **PL-A6 Ledger readiness**: the pass waits until the ledger's day equals today's date; fallback time 09:00 Brussels (a setting); one retry after an error, 60 minutes later.
- **PL-A7 Venue status file**: under the attention cache's `_status` folder, written atomically; five samples per venue; reasons redacted with the existing helper.
- **PL-A8 Kraken names**: a venue-specific map next to the Kraken fetcher (BTC to XBT, DOGE to XDG); the tradeability alias table stays for scaled contracts only.
- **PL-A9 Fact memory**: a day-scoped file per venue under the attention cache; cleared at the UTC day change.
- **PL-A10 Digest line source**: the digest builder reads the pass record; no new dependency between the supervisor and the bot process.
- **PL-A11 Hourly Wikimedia cap**: a setting with a default well above today's volume (recommended 300 calls an hour), counted across both endpoints.

## Open Questions

None. QA-1 was answered on 09-12-26 (option A) and is recorded as OD-A8.

## Background / Research Findings

### B1. Current system (verified 08-12-26, read-only)

- The bot is a separate process started hidden by the PC launcher; it long-polls Telegram, runs `tick()` between polls and mirrors its heartbeat into the supervisor row `narrative-bot` [REPO `llm_onboarding_bot.py:41`, `:146-160`, `:204-223`; `supervisor_adapters.py:728`].
- The daily pass: mode and pause checks, provider availability, a sweep (expiry, queued deliveries, held re-checks, interrupted approvals), then definitions, keywords and coins, stopping at the first provider stop [REPO `llm_onboarding_run.py:195-242`].
- Coins are eligible when they are ledger members with class normal, not placed, without a blocking record since their requeue time, not attempted today and not expired twice, capped at 3 a day, oldest first [REPO `:382-412`].
- V6 confirms Trends only on `use-term` or `use-topic` from the campaign file, which never stores those words (RC-1); V7 drops the Wikipedia part on any failure [REPO `llm_onboarding_validate.py:200-231`].
- The venue job runs `refresh_once` across Binance, Coinbase, Kraken and DefiLlama with pauses capped at 0.25 s and returns current, warning (`partial_venue_failure`, `no_venue_data`) or unavailable without naming a venue [REPO `supervisor_adapters.py:532-576`].
- The supervisor retries a warning after 60 s, doubling to at most an hour, unless the job sets the next attempt itself [REPO `freshness_supervisor.py:1078-1093`].

### B2. Functional requirements

| Id | Requirement | Grounding | AC |
|---|---|---|---|
| FR-A1 | The pass result carries run outcome, counts, per-candidate entries and a key per branch; the record is persisted atomically after every pass | RC-5, C-1.1c/d/e | AC-A1 |
| FR-A2 | A guard fails when a pass branch has no key | OI-3 | AC-A1 |
| FR-A3 | The bot attaches a rotating, redacting file handler at start; one summary line per pass | RC-4, C-1.1b/f | AC-A2 |
| FR-A4 | `/status` renders the pass record, open records with reasons, venue health, universe counts and budgets | C-1.1g, FL-6 | AC-A3 |
| FR-A5 | The digest builder adds one line from the pass record when created is 0 and something is stuck | C-1.1h | AC-A4 |
| FR-A6 | V6 has no held state; the Trends part is confirmed, owner or optional; only confirmed names are applied | RC-1, C-1.4d, OD-A2 | AC-A5 |
| FR-A7 | Trends confirmation applies the selection rule to stored campaign records; overlay-approved names count as decided | RC-1, RC-8 | AC-A6 |
| FR-A8 | One-time migration of held and needs-naming records; neither state is entered again | C-1.4d | AC-A7 |
| FR-A9 | V7 and the resolver pass the coin's name; parenthetical-insensitive first-sentence test; redirect accepted under the other checks; no owner wait | RC-6, C-1.2a/b/e/g | AC-A8 |
| FR-A10 | One shared Wikimedia pacer at 0.5 s for both endpoints; Retry-After on 429 and 503; hourly cap; shape check | C-1.2c/d | AC-A9 |
| FR-A11 | Per-venue counts and samples persisted; reason names venues | C-1.3a/i | AC-A10 |
| FR-A12 | Pauses never below a venue's declared pace; IPv4 transport | RC-2, C-1.3c | AC-A11 |
| FR-A13 | Day-scoped fact memory; coin-level failures set the next attempt to the next daily slot; venue outages keep the back-off | C-1.3b/h | AC-A12 |
| FR-A14 | Answer classes per venue; Kraken names | C-1.3e/f/g | AC-A13 |
| FR-A15 | The pass waits for today's ledger, has a fallback time, and retries once after an error | RC-3 | AC-A14 |
| FR-A16 | `/requeue` closes the open record as requeued | FL-6, CX-8 | AC-A17 |

### B3. Skip-key map

The full map, with line numbers, is RESEARCH N1.1 (29 branches across the run, definitions, keywords, eligibility, coin and delivery stages). The keys are: `run:mode_off`, `run:paused`, `run:no_provider`, `run:error:<class>`, `run:ledger_not_ready`, `run:ledger_stale`; `def:done_or_open`, `def:excluded`, `def:no_members`; `kw:no_definition`, `kw:open`, `kw:excluded`; `<stage>:provider_error`, `<stage>:invalid`, `stop:<reason>`; `coin:no_allowed_narratives`, `coin:ledger_missing`, `coin:not_member:<state>`, `coin:class_unknown`, `coin:class_<class>`, `coin:already_placed`, `coin:blocking_<state>`, `coin:attempted_today`, `coin:expired_twice`, `coin:daily_cap`, `coin:detail_unavailable`, `coin:site_class_<class>`, `coin:forbidden_content`; delivery `coin:sent`, `coin:queued_quiet`, `coin:not_due`, `coin:no_telegram`, `coin:send_failed`. The key `coin:held_trends` disappears with FR-A6.

### B4. Venue answer classes

| Venue | Answer | Class | Effect |
|---|---|---|---|
| Binance | 200 with rows | data | stored |
| Binance | 400 with code -1121 (invalid symbol) | not listed | fact, remembered for the day |
| Binance | 429 or 418 | rate limited | venue stopped for this run; named |
| Binance | 451 | blocked | venue-level; named |
| Coinbase | 200 with rows | data | stored |
| Coinbase | 404 | not listed | fact |
| Coinbase | 400 | failed ("HTTP 400") | coin-level; retried next day; probe OP-3 settles its meaning |
| Coinbase | 429 | rate limited | venue stopped for this run |
| Kraken | result with rows | data | stored |
| Kraken | error "Unknown asset pair" | not listed | fact |
| Kraken | error `EAPI:Rate limit exceeded` or `EService: Throttled` [OW-8], or `EGeneral:Too many requests` [DIR] | rate limited | back-off within the run, then venue stopped |
| Kraken | other error | failed | coin-level |
| DefiLlama | 200 with points | data | stored |
| DefiLlama | no protocol (pinned) or 4xx | not listed or empty | fact |
| DefiLlama | 5xx | server error | coin-level |
| any | timeout, connection error | network error | coin-level; venue-level when every coin on the venue fails |

### B5. Wikipedia golden cases (fixtures recorded from the REST page summary shape)

| Case | Candidate title | Canonical | First sentence | Expected |
|---|---|---|---|---|
| W-1 | Aptos (blockchain) | Aptos (blockchain) | "Aptos is a layer-1 blockchain ..." | applied (name "Aptos" found) |
| W-2 | a short name that redirects | the coin's full article title | names the coin; crypto terms present | applied (redirect accepted) |
| W-3 | the same redirect, title already held by another coin | | | pending, "title already assigned" |
| W-4 | a disambiguation page | | | pending, "disambiguation page" |
| W-5 | a standard article without crypto terms | | | pending, "no crypto terms" |
| W-6 | no page (404) | | | no article |
| W-7 | 200 without `type` or `titles` | | | unavailable (not "not an article") |

The directive's own examples are "Aptos (blockchain)" and "Ondo" to "Ondo Finance"; the fixtures use those strings but are recorded shapes, not live pages.

### B6. Pass record (requirement level; final names in PLAN)

`{day, started_at, ended_at, outcome, ledger_day, counts: {checked, created, sent, queued, held, invalid}, skip_counts: {key: n}, candidates: [{symbol, stage, outcome, skip_key, detail}], stops: [reason], error: class | null}`. No message text, no keys, no evidence quotes.

### B7. Failure modes

| Failure | Behaviour after slice A |
|---|---|
| The 07:40 refresh fails | the pass runs at the fallback time with `run:ledger_stale` |
| The pass raises | `run:error:<class>`, one alert, one retry an hour later, then the day is closed |
| Telegram is down at 08:00 | records stay proposed and are retried by the sweep (as today); `coin:send_failed` counted |
| A venue rate-limits | that venue stops for the run; the reason names it; back-off |
| One coin keeps failing on one venue | the job reads warning with that coin named; retried at the next daily slot |
| Wikimedia answers 429 | Retry-After honoured, then the coin's article reads unavailable for the day |
| The campaign file is missing or unreadable | every Trends part reads unconfirmed (optional); nothing is held |

### B8. Test grounding and pre-merge commands

Rewritten tests (RESEARCH Test Gap Analysis): `test_trends_verdict_reads_campaign_file`, `test_daily_tick_runs_once_per_brussels_day`, `test_held_recheck_then_needs_naming`, `test_trends_duplicate_or_invalid_or_unverified_is_held`, `test_wikipedia_refusals_wait_for_the_owner`, `test_commands_status_pause_resume_requeue`. Kept: `test_wikipedia_failures_drop_the_part`, `test_next_run_is_the_next_daily_slot_or_an_hour_after_a_failure`, the deploy-shape and guard tests. New: OT-01 to OT-15 in `api/tests/data/attention/`, `api/tests/data/` (`test_logbook_and_hardening.py` holds the venue-job tests, `test_telegram_notifier.py` the digest tests).

Pre-merge commands (the directive's, with the paths corrected, CX-6):

```powershell
uv run --project api --frozen python -m pytest api/tests/data/attention api/tests/analytics/attention api/tests/analytics/narrative api/tests/pair_trading api/tests/data/test_spot_volume.py api/tests/data/test_logbook_and_hardening.py api/tests/data/test_telegram_notifier.py api/tests/data/test_freshness_supervisor.py -q
uv run --project api --frozen python -m pytest api/tests/tooling_guards/test_freshness_coverage_guards.py api/tests/tooling_guards/test_no_github_data_jobs.py api/tests/deploy/test_deploy_config_shape.py api/tests/deploy/test_deploy_r12_guards_shape.py api/tests/deploy/test_llm_deploy_shape.py -q
pnpm --filter web test -- lib/__tests__/freshness-coverage-guard.test.ts
pnpm --filter web build:islands
pnpm --filter web exec tsc --noEmit
```

### B9. Traceability

| Finding | Requirement | Criterion | Scenario |
|---|---|---|---|
| RC-1, RC-8, C-1.4d | FR-A6, FR-A7, FR-A8 | AC-A5, AC-A6, AC-A7 | OT-06, OT-07 |
| RC-2, C-1.3c | FR-A12 | AC-A11 | OT-11 |
| RC-3 | FR-A15 | AC-A14 | OT-14 |
| RC-4 | FR-A3 | AC-A2 | OT-03 |
| RC-5 | FR-A1, FR-A2 | AC-A1 | OT-01, OT-02 |
| RC-6, C-1.2a/b/e/g | FR-A9 | AC-A8 | OT-08 |
| C-1.2c/d | FR-A10 | AC-A9 | OT-09 |
| C-1.1g, FL-6 | FR-A4 | AC-A3 | OT-04 |
| C-1.1h | FR-A5 | AC-A4 | OT-05 |
| C-1.3a/i | FR-A11 | AC-A10 | OT-10 |
| C-1.3b/h | FR-A13 | AC-A12 | OT-12 |
| C-1.3e/f/g | FR-A14 | AC-A13 | OT-13 |
| CX-8 | FR-A16 | AC-A17 | OT-15 |
| live behaviour | all | AC-A15 | OH-01, OH-02 |
| guards | all | AC-A16 | guard suites, OA-02 |

### B10. Owner intent (verbatim, 08-12-26)

- Mandate: "All recurring human decisions happen exclusively inside the Telegram bot channel (`mysite-narrative-bot`). Outside one-time setup, there must be zero manual JSON edits, zero manual Git PRs to activate newly onboarded coins in /narrative or /pair-trading, and zero silent stuck states."
- Slice A as the directive states it: "`narrative-bot.log` + `last_daily_pass.json` log per-coin skip histograms on every daily pass; `/status`, `/requeue`, `/pause`, `/resume` work in Telegram." "V7 Wikipedia fixes `ctx.name` + redirects, `wikipedia.py` paces at `0.5s` (≤120 req/min), and neither Wikipedia nor V6 Trends blocks/holds coin proposals." "`attention_discovery` pins IPv4, migrates DefiLlama to bulk snapshot, writes `spot_volume_last_run.json`, and clears the 12-06 `partial_venue_failure` warning."

### B11. Risks carried into PLAN

OK-1 (a wrong Trends name), OK-2 (a burst of re-proposals), OK-3 (dependence on the 07:40 refresh), OK-4 (longer venue job), OK-5 (IPv4 on an IPv6-only network), OK-12 (Wikimedia's unpublished User-Agent tier), OK-13 (the guarded word), OK-14 (log rotation on Windows). Details and mitigations: RESEARCH N7.

### B12. Change log

- **v1 (08-12-26)**: first SPEC for slice A, from the owner's follow-up directive and the follow-up RESEARCH. Differences from the directive, each with its reason: the launcher stays unchanged (RC-4); `/status` and the other commands are extended, not added (C-1.1g); DefiLlama bulk moves to slice C unless the owner says otherwise (QA-1); the Wikimedia "200 a minute" and `ratelimited` body claims are replaced by Retry-After handling, a shape check and an hourly cap (C-1.2c/d); "clears the warning" becomes "names the venue and retries correctly" plus a live check (CX-9); added from the research: Trends confirmation from the stored vocabulary (RC-1), pass timing (RC-3), venue pacing (RC-2), requeue closing (CX-8).
- **v1.1 (09-12-26)**: the owner's answers. QA-1 answered (option A) and recorded as OD-A8; CX-1 to CX-12 accepted (OD-A9); the owner's guardrails recorded as OD-A10 (the branch-map guard stays) and OD-A11 (golden cases and pre-merge gates intact), with a matching constraint; the order and strategy as OD-A12; Status READY; Open Questions "None". No acceptance criterion changed (still 17). Baseline check: main moved from 47fd27d to 8b406b9 (Pair Trading PRs #271 and #273). The only slice A file they touch is `api/data/supervisor_adapters.py`, with one line added at line 796, below every line this SPEC and its RESEARCH cite in that file, so the citations in B1 still hold.

---

## Phase-End Recommendation Gate (vc-agent-strategy-compare)

- **SPEC status**: all sections present; no open questions; **READY** (09-12-26).
- **Next step (approved by the owner, 09-12-26)**: INNOVATE for slice A with the sequential strategy, starting now. The optional probes OP-2 and OP-4 may run on the PC at any time to size the migration; INNOVATE does not wait for them.
- **Score**: 4/7. Signals: S1 multi-package (api and the deploy pin), S3 several viable directions (pass timing, fact memory, digest source), S6 secrets in the blast radius (log redaction), S7 more than 5 files. Not present: S2 public API change, S4 phase program, S5 owner-asked depth for this slice.

| Option | What | Agent count | Fit |
|---|---|---|---|
| **A Sequential (recommended)** | One INNOVATE agent (sonnet), then PLAN, PVL, EXECUTE (opus), EVL, UP and an independent review | about 7 | The fixes are coupled through the pass record; one context holds them comfortably. |
| B Parallel subagents | Two INNOVATE agents: bot and validators; venue job | 2 + merge | The two halves share almost nothing, but the gain is small at this size. |
| C Workflow | A deterministic pipeline with a barrier | about 9 | More structure than an RT2 slice needs. |
| D Agent team | Specialists coordinating live | 6 to 8 | Unneeded coordination cost. |

```
Score: 4/7 (S1, S3, S6, S7)
Recommended strategy: Sequential, one agent per phase step
Agent count: about 7 (INNOVATE, PLAN, PVL, EXECUTE, EVL, UP, review)
Model: sonnet everywhere except EXECUTE (opus)
Cost guard: not triggered
Rationale: a small, coupled RT2 slice; parallelism would save little and risk two views of the pass record.
```

## SPEC Gaps (inner-loop reference)

> **Convention note, not part of the SPEC body.** This SPEC is frozen once INNOVATE begins. When an inner-loop phase finds a gap against it, the phase report records the gap under its own `## SPEC Gaps` heading with a backlog note, and the loop continues. UPDATE PROCESS scores each acceptance criterion at closeout; an unmet criterion becomes a backlog note.
