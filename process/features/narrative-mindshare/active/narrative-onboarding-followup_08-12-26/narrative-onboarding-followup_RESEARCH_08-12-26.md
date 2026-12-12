# Narrative onboarding follow-up (Telegram-only, zero-touch): RESEARCH

- Feature: narrative-mindshare
- Proposed task folder: `process/features/narrative-mindshare/active/narrative-onboarding-followup_08-12-26/`
- Phase: RESEARCH (RIPER-5), read-only. Nothing on the site was edited, pulled, built or restarted (D-37). Code was read at `main` 47fd27d (08-12-26, the merge of PR #269) in a clean clone and in staged copies of the live checkout; the two match except for line endings.
- Date: 08-12-26. Version 1.
- Material under study: the owner's "Follow-Up Spec Directive for Opus: Root-Cause Fixes, Zero-Touch Universe Onboarding (Telegram-Only), and Synergy with the $0 Narrative & Pair Trading Pipelines" (08-12-26, 21:12 UTC). Its owner mandate and invariants are owner intent. Its technical claims are material, and each one is checked below.
- Skills followed: vc-context-discovery, vc-plan-discovery, vc-scout, vc-risk-evidence-pack and vc-test-coverage-plan, so that vc-generate-spec can consume this file.
- Companions (same folder): `narrative-onboarding-followup_SPEC-A_08-12-26.md` (slice A, live fixes), `narrative-onboarding-followup_SPEC-B_08-12-26.md` (slice B, zero-touch onboarding and pair activation), and the program SPEC `narrative-zero-cost-pipeline_SPEC_08-12-26.md`, now version 2.1, which absorbs slice C in its section B17.
- Id prefixes, chosen so they never collide with the program RESEARCH: N0 to N9 are sections; RC are root causes found here; C-1.1a style ids are directive claims; FL-1 to FL-8 are the directive's flaws; CX are corrections to the directive; GV are golden vectors; OT, OH and OA are test scenarios (Fully-Automated, Hybrid, Agent-Probe); OI is test infrastructure; OK are risks; OP are owner probes; OW are web sources; QA and QB are owner questions for slices A and B.
- Protocol sections: `## Scope and Blast Radius`, `## Key Facts`, `## Library/API Findings`, `## Test Gap Analysis`, `## Infra Improvement Suggestions` and `## Open Questions` are the named sections the research exit gate asks for. N0 to N9 hold the detail they summarise.

## Evidence labels

| Label | Meaning |
|---|---|
| [REPO] | Read at main 47fd27d; `path:line` given. |
| [HIST] | Read in git history; commit and date given. |
| [TEST] | An existing test pins the behaviour (test name given). |
| [WEB] | Read on a provider or project page on 08-12-26 (OW ids in N9). "secondary" marks a page that is not the provider's own. |
| [MATH] | Recomputed in this session with a stdlib-only Python script; inputs stated next to the result. |
| [DIR] | A directive claim that was not independently checked. |
| [INF] | Inference from the facts above it; treat as a hypothesis. |

Verdicts used in the claim tables: **VERIFIED**, **PARTLY** (true with a correction), **CONTRADICTED**, **UNVERIFIED** (cannot be checked read-only; an owner probe or PLAN check is named).

---

## Scope and Blast Radius

| Surface | Existing parts read (all under `api/` unless noted) | What the follow-up changes | Slice | Tier |
|---|---|---|---|---|
| Bot diagnostics | `data/attention/llm_onboarding_bot.py`, `llm_onboarding_run.py`, `llm_onboarding_telegram.py`, `data/logging_config.py`, `data/supervisor_adapters.py` (`sync_narrative_bot_heartbeat`), `data/telegram_notifier.py` (the 08:00 digest), `deploy/start-narrative-bot.ps1` | pass record with a key per skip branch, Python log file, `/status` content, digest line, pass timing | A | RT2 |
| Trends and Wikipedia checks | `llm_onboarding_validate.py` (V6, V7), `onboarding_resolver.py`, `onboarding_sources.py`, `wikipedia.py`, `llm_onboarding_bot.campaign_trends_verdict`, `trends_select.py` | both become optional enrichment that never holds a coin; name and redirect fixes; shared pacing | A | RT2 |
| Venue refresh | `supervisor_adapters.run_attention_discovery`, `data/spot_volume_refresh.py`, `data/attention/spot_volume.py`, `data/attention/defillama.py` | venue status file, venue-named reason, real pacing, IPv4, remembered facts, answer classes | A | RT2 |
| Coin ledger | `coin_ledger.py`, `data/coin_onboarding.json`, `scripts/refresh_attention.py` (`_universe_rows`, `_run_classify`), `universe_store.py`, `onboarding_store.py` | rolling probation, exit with history, point-in-time record, watching coins collected up to rank 120 | B | RT3 |
| Class | `coin_class.py` | a Telegram-confirmed class read after the owner's repo lists | B | RT3 |
| Tradeability | `tradeable_markets.py` | Binance, Bybit and Hyperliquid, from daily lists written on the PC | B | RT3 |
| Overlays | `llm_onboarding_overlay.py` (`FILES`, schemas, `apply_all`, `read_approved`) | two new approved files: pair identity and coin metadata | B | RT3 |
| Telegram card | `llm_onboarding_telegram.py` | one card per coin with four buttons; class buttons | B | RT3 |
| Pair Trading | `data/pair_trading/identity.py`, `collector.py`, `universe.py`, `analytics/pair_trading/collection.py`, `scripts/pair_trading_identity_probe.py`, `data/pair_trading/sources.json` | registry overlay merge; inactive coins stop new collection after a grace day | B | RT3 |
| Discovery gating | `analytics/attention/discovery.py:447`, `universe_classes.py:116` | enforce parity with the overlays | B | RT3 |
| Slice C (program) | `discovery.json`, `analytics/narrative/mindshare.py`, new collectors, entity matcher, calibration | absorbed by the program SPEC v2.1 (B17); no new design here | C | RT3/RT4 |

Outside the blast radius: GitHub workflows (D-36), the live checkout (D-37), the web build (slices A and B change no page code; the pages read the overlays server-side), Reddit and X collection (D-32, D-36).

## Key Facts

1. **RC-1 (decisive, new): the Trends check can never confirm a new coin.** V6 confirms only when the stored campaign verdict is `use-term` or `use-topic` [REPO `llm_onboarding_validate.py:31`, `:212-214`]. The campaign file stores the *interest* verdict (`ok`, `too-little-interest`, `quiet-then-surge (waking up)`) [REPO `trends.py:103-115`, `trends_groups.py:192`, `:225`, `:255`]. `use-term` and `use-topic` are computed by the selector and never written to the campaign metrics [REPO `trends_select.py:173-177`]. The reader also needs `outcome == "ok"` exactly, while the selector accepts any outcome that starts with "ok" [REPO `llm_onboarding_bot.py:234`; `trends_select.py:110`]. So every coin the owner has not already named in the Trends keyword file is held for 7 days, then set to `needs_naming` with an alert that asks for a hand edit [REPO `llm_onboarding_run.py:253-274`]. The reader's test feeds a fake `"verdict": "use-term"` and cannot see this [TEST `test_trends_verdict_reads_campaign_file`].
2. **RC-2 (new): the attention_discovery job overrides every venue's pacing.** It caps each pause at 0.25 s [REPO `supervisor_adapters.py:540`]; from 04-12 to 07-12 it did not pause at all [HIST d30ab70 04-12-26 and 5e9b7ee 06-12-26: `sleep=lambda _s: None`; 8236ab7 07-12-26 introduced the 0.25 s cap]. Kraken limits public OHLC by IP and pair and gives 1 s as the safe delay [WEB OW-4, OW-5]; the repo's own Kraken pace is 1.2 s [REPO `spot_volume.py:26`]. This is the most likely cause of the venue failures behind `partial_venue_failure` since 06-12 [INF; probe OP-3 confirms it from the new status file].
3. **RC-3 (new): the daily pass runs just after midnight Brussels, not at 07:50.** `tick()` runs `run_daily` whenever the stored pass day differs from today [REPO `llm_onboarding_bot.py:146-156`], so the pass works on yesterday's ledger, which the 07:40 refresh replaces seven hours later. `set_pass_day` runs only after `run_daily` returns; an exception is logged and swallowed [REPO `:214-217`], so a failing pass repeats on every loop round.
4. **RC-4: the bot's Python log lines are lost.** `main()` calls `logging.basicConfig`, which writes to stderr [REPO `llm_onboarding_bot.py:285`], and the launcher starts Python hidden with no redirect [REPO `deploy/start-narrative-bot.ps1:56`]. Redirecting in the launcher is the wrong fix: PR #269 has just removed a stderr-under-`Stop` trap from another launcher step [HIST 47fd27d], and a deploy-shape test pins this line [TEST `test_llm_deploy_shape`]. The repo already has the right tool: `configure_service_logging` (rotating file, secret-redacting filter, no file under pytest unless a folder is given) [REPO `logging_config.py:18`, `:70-83`].
5. **RC-5: the pass record cannot explain a zero.** `PassResult` holds ran, reason, created, sent and alerts only [REPO `llm_onboarding_run.py:56-62`]; 29 distinct skip and outcome branches across the run, definition, keyword, eligibility and coin stages leave no trace (N1.1 map).
6. **RC-6: the V7 name bug is real.** V7 passes the proposed title as the coin name [REPO `llm_onboarding_validate.py:225`]; the first-sentence check then looks for the whole title ("Aptos (blockchain)") or the symbol as a whole word [REPO `onboarding_resolver.py:74-75`], so a disambiguated title fails. Any redirect is "pending" [REPO `:72-73`]. In V7 a failure only drops the Wikipedia part and the proposal still goes out [REPO `llm_onboarding_validate.py:226-230`; TEST `test_wikipedia_failures_drop_the_part`]. In the 07:40 resolver a pending verdict waits for the owner [TEST `test_wikipedia_refusals_wait_for_the_owner`], which the mandate now rules out.
7. **Wikimedia 2026 limits are per hour and not fully published.** They roll out "in phases during March/April 2026". The published tiers are 500 requests an hour unidentified, "low" (no number) for User-Agent-only clients and 10,000 an hour authenticated, signalled by 429 or 503 with Retry-After, with 3 or fewer concurrent requests recommended [WEB OW-2; OW-1 says exact numbers were still being finalised on 02-03-26]. The pageviews API states no fixed limit but asks for sequential requests and an identifying User-Agent [WEB OW-3]. The directive's "200 per minute" appears on none of these pages. The repo's calls are already sequential and the pageviews call honours Retry-After [REPO `http_retry.py:58-85`, `wikipedia.py:41-43`]. So 0.5 s is a sensible margin, not the fix for a proven breach (C-1.2c).
8. **FL-7 is real: an approved coin reaches /pair-trading with no bars.** The registry loader reads only the committed file or the explicit path [REPO `identity.py:12-13`, `:75-81`], the collector takes only verified rows from it [REPO `collector.py:143-157`], and the identity probe never writes the registry [REPO `pair_trading_identity_probe.py:16-19`]. The probe's verification rules and `apply_approved` already exist and can be reused [REPO `:20-35`, `:749`].
9. **The collector collects every registry coin, whatever its universe state** [REPO `collector.py:146-157`]. Stopping collection for inactive coins needs a new selection rule.
10. **Tradeability today rests on Hyperliquid and the zero-volume rule.** "Binance has no stored list yet, so today it is `missing`" [REPO `tradeable_markets.py:22-23`]; no Bybit list exists. Pair Trading approves bars from `binance-spot` and `bybit-spot` only; `hyperliquid-perp` is pending [REPO `sources.json`].
11. **Shadow mode admits new coins by design.** Ledger gating applies only in enforce mode [REPO `discovery.py:447`; `universe_classes.py:116`], and `coin_onboarding.json` is in shadow.
12. **The operator commands already exist.** `/status`, `/pause`, `/resume` and `/requeue <SYMBOL>` are implemented and tested [REPO `llm_onboarding_telegram.py:465-498`; TEST `test_commands_status_pause_resume_requeue`]. What is missing is content (pass, skips, venues, universe counts) and a requeue that closes the stuck record (FL-6 is contradicted as stated).
13. **The directive's pre-merge commands name two test folders that do not exist** (`api/tests/data/pair_trading`, `api/tests/analytics/pair_trading`). The pair tests live in `api/tests/pair_trading/` (CX-6).

---

## N0. Pre-spec verification checklist (directive section 0)

| # | Directive item | What was read | Result |
|---|---|---|---|
| 1 | Tail of `run_attention_discovery()`, `spot_volume_refresh.py`, `spot_volume.py`, `defillama.py` | `supervisor_adapters.py:532-576`; `spot_volume_refresh.py:35-101`, `:198-213`; `spot_volume.py:26-95`; `defillama.py` | Done. `partial_venue_failure` (`:566-570`) carries no venue, symbol or count; pacing is capped at 0.25 s (`:540`, RC-2). |
| 2 | `eligible()` and `keywords()`, so every skip maps to a key | `llm_onboarding_run.py:195-225`, `:303-472`, `deliver` `:158-182` | Done. 29 branches (N1.1). The directive's key list covers 8 of them, two under misleading names. |
| 3 | V6 and V7, the resolver, `wikipedia.py` | `llm_onboarding_validate.py:31`, `:200-231`, `:254-262`; `onboarding_resolver.py:58-83`; `onboarding_sources.py:130-151`; `wikipedia.py:14-64` | Done. RC-1 and RC-6. |
| 4 | Ledger, class, tradeability, overlay, pair universe, identity, `sources.json`, `collection.py` | `coin_ledger.py:11-150`; `coin_class.py`; `tradeable_markets.py:1-60`; `llm_onboarding_overlay.py:27-80`, `:206`, `:355`; `pair_trading/universe.py:1-61`; `identity.py:1-137`; `sources.json`; `analytics/pair_trading/collection.py:1-30` | Done. `collection.py` is the read-only /collection view; the bar collector that the overlay must reach is `api/data/pair_trading/collector.py` (CX-5). |
| 5 | Compatibility with main (Pair Trading Phase 08) and PR #268 | git history | main is 47fd27d (08-12-26): PR #269 (launcher stderr fix) on top of PR #270 (Pair Trading Phase 08 close-out). PR #268 (`fix/pair-probe-heartbeat-over-task-state`) is already merged and touches only the pair probe's health check. No slice A or B file overlaps it except the shared supervisor adapter module, where the functions differ. Compatible. |

---

## N1. Root causes, claim by claim (directive Part 1)

### N1.1 Bot diagnostics (directive 1.1)

| Id | Directive claim | Verdict | Evidence | Where the SPEC takes it |
|---|---|---|---|---|
| C-1.1a | The launcher drops Python stdout/stderr, so all Python logging is lost | **VERIFIED**, but the cause sits in Python | launcher `:56` has no redirect and `run-hidden.vbs` runs the window hidden; `basicConfig` to stderr at `llm_onboarding_bot.py:285` (RC-4) | SPEC-A: a Python file handler; launcher unchanged |
| C-1.1b | Attach a redacted rotating handler in the bot, writing to the overlay's log folder | **PARTLY**: right goal; reuse `configure_service_logging(service, log_dir=...)` (5 MB x 5 rotation, `SecretRedactingFilter`) and add the LLM key redaction from `llm_client.redact` [REPO `llm_client.py:60`]. The overlay log folder exists and nothing writes to it yet [REPO `llm_onboarding_overlay.py:73-74`]. The launcher writes a different file (`%LOCALAPPDATA%\my_site\logs\narrative-bot.log`), so the two never share a file lock | `logging_config.py:18`, `:70-83` | SPEC-A PL-A1 |
| C-1.1c | `PassResult` has no skip breakdown | **VERIFIED** | `llm_onboarding_run.py:56-62` | SPEC-A AC-A1 |
| C-1.1d | The skip keys `already_placed`, `not_member_probation`, `non_normal_class`, `unknown_class`, `blocking_proposal_<state>`, `attempted_today`, `definitions_missing`, `budget_capped`, `eligible_queued` | **PARTLY**: incomplete (table below). `budget_capped` names the daily coin cap, which is not a budget; `definitions_missing` is really "no narrative has an approved definition" | below | SPEC-A AC-A1 |
| C-1.1e | Persist `state/last_daily_pass.json` with the atomic JSON helper | **VERIFIED compatible**: the guard bans raw `os.replace(` and `.to_parquet(` only [REPO `test_freshness_coverage_guards.py:250-268`] | | SPEC-A PL-A2 |
| C-1.1f | One structured summary line per pass | **VERIFIED missing**: the only line is `llm_onboarding_bot.py:155`, and it is lost (RC-4) | | SPEC-A AC-A2 |
| C-1.1g | Add a read-only `/status` command | **CONTRADICTED**: it exists [REPO `llm_onboarding_telegram.py:469-481`] and shows mode, pause, open records by kind and state, calls and neurons. Missing: last pass, skip counts, held reasons, venue health, universe counts | | SPEC-A AC-A3 |
| C-1.1h | One digest line when nothing was created and a candidate is stuck | **VERIFIED missing**: the supervisor only mirrors the bot's heartbeat into its row [REPO `supervisor_adapters.py:728`] | | SPEC-A AC-A4 |
| RC-3 | (not in the directive) The pass runs at midnight on yesterday's ledger; an exception repeats it every round | **new** | `llm_onboarding_bot.py:146-156`, `:214-217` | SPEC-A AC-A14 |

**Skip and outcome map.** Every branch of the daily pass, with the key the SPEC requires. "Directive" shows the directive's name where one exists.

| Stage | Branch | Line (`llm_onboarding_run.py` unless noted) | Directive | Required key |
|---|---|---|---|---|
| Run | mode off | 197 | | `run:mode_off` |
| Run | paused | 200 | | `run:paused` |
| Run | no usable provider | 213-217 | | `run:no_provider` |
| Run | the pass raised | `llm_onboarding_bot.py:151`, `:214-217` | | `run:error:<exception class>` |
| Run | today's ledger not written yet (new, AC-A14) | | | `run:ledger_not_ready`, then `run:ledger_stale` after the fallback time |
| Definitions | already approved, or a record is open | 310 | | `def:done_or_open` |
| Definitions | rejected more often than the redraft limit (alert) | 312 | | `def:excluded` |
| Definitions | no member coin with a description | 317 | | `def:no_members` |
| Any model stage | provider stop (budget-exhausted, neuron-cap, over-limit, no-provider) | 282, 324, 362, 444 | `budget_capped` (partly) | `stop:<reason>` |
| Any model stage | provider error other than an invalid answer | 326, 364, 446 | | `<stage>:provider_error` |
| Any model stage | answer failed validation | 333, 372, 454 | | `<stage>:invalid` |
| Keywords | no approved definition, or a record is open | 353 | `definitions_missing` (partly) | `kw:no_definition`, `kw:open` |
| Keywords | rejected more often than the redraft limit (silent today) | 356 | | `kw:excluded` |
| Eligibility | no narrative has an approved definition | 384 | `definitions_missing` | `coin:no_allowed_narratives` |
| Eligibility | no coin ledger | 387 | | `coin:ledger_missing` |
| Eligibility | not a member (watching or inactive) | 399 | `not_member_probation` | `coin:not_member:<state>` |
| Eligibility | class not normal | 399 | `non_normal_class`, `unknown_class` | `coin:class_unknown`, `coin:class_<class>` |
| Eligibility | already placed | 399 | `already_placed` | `coin:already_placed` |
| Eligibility | a blocking record since the last requeue | 403 | `blocking_proposal_<state>` | `coin:blocking_<state>` |
| Eligibility | attempted today | 405-407 | `attempted_today` | `coin:attempted_today` |
| Eligibility | expired twice | 408 | | `coin:expired_twice` |
| Eligibility | over the daily coin cap (3) | 412 | `budget_capped` (misnamed) | `coin:daily_cap` |
| Coin | no CoinGecko detail | 418 | | `coin:detail_unavailable` |
| Coin | site class not normal | 422 | | `coin:site_class_<class>` |
| Coin | forbidden content in the evidence | 440 | | `coin:forbidden_content` |
| Coin | held by Trends (removed by AC-A5) | 466 | | `coin:held_trends` |
| Delivery | sent | 470, `deliver` 158-182 | | `coin:sent` |
| Delivery | queued for the quiet-hours time | 163-166 | `eligible_queued` | `coin:queued_quiet` |
| Delivery | not due, no Telegram, or the send failed | 167-177 | | `coin:not_due`, `coin:no_telegram`, `coin:send_failed` |

### N1.2 Wikipedia (directive 1.2)

| Id | Directive claim | Verdict | Evidence | SPEC |
|---|---|---|---|---|
| C-1.2a | V7 passes the proposed title as the name, so "Aptos (blockchain)" fails the first-sentence test | **VERIFIED** (RC-6) | `llm_onboarding_validate.py:225`; `onboarding_resolver.py:74-75`; `_word` is a whole-word, case-folded match [REPO `:45-46`] | SPEC-A AC-A8 |
| C-1.2b | Valid redirects are rejected | **VERIFIED**: any canonical title that differs from the candidate is `pending: redirect to another title` | `onboarding_resolver.py:72-73`; the page reader follows redirects and returns the target's title [REPO `onboarding_sources.py:136`, `:145`] | SPEC-A AC-A8 |
| C-1.2c | Since 31-03-26 Wikimedia enforces 200 requests a minute for compliant unauthenticated bots (10 a minute without), and 0.25 s (240 a minute) breaks it | **PARTLY / UNVERIFIED numbers**: limits exist and roll out in March and April 2026, but the published tiers are per hour (500 an hour unidentified; "low" for User-Agent-only; 10,000 an hour authenticated) and are "subject to experimentation and change" [WEB OW-2]; on 02-03-26 the exact numbers were still being finalised [WEB OW-1]; the pageviews API has no fixed limit and asks for sequential calls [WEB OW-3]. Our calls are sequential, about 150 pageview calls a day at N = 150 plus at most 8 page summaries | `wikipedia.py:22-26`; `onboarding_sources.py:130-151` (page summaries are **not** paced at all) | SPEC-A AC-A9: 0.5 s on both endpoints through one pacer, Retry-After honoured, an hourly cap as a setting |
| C-1.2d | Check 200 bodies for `"code": "ratelimited"` | **UNVERIFIED** for these endpoints: that error object belongs to the Action API. The robust rule is that a 200 without the expected shape is `unavailable` | pageviews: no items gives "empty response" [REPO `wikipedia.py:56-62`]; page summary: a body without `type` becomes "not an article", a mislabel [REPO `onboarding_sources.py:143-149`, `onboarding_resolver.py:70-71`] | SPEC-A AC-A9 |
| C-1.2e | Wikipedia carries 4% of v4 and must never gate onboarding | **CONTRADICTED as a current gate, VERIFIED as lost data**: `eligible()` never looks at Wikipedia, and V7 drops only the part. What is lost is the article, and the 07:40 resolver's pending items wait for a hand edit | `llm_onboarding_run.py:382-412`; resolver test above | SPEC-A AC-A8 |
| C-1.2f | Missing pages record an explicit `no-article` state | **VERIFIED as existing** for pageviews (`wikipedia.py:33`, `:48-49`); the resolver and V7 use free-text reasons | | SPEC-A AC-A8 |
| C-1.2g | Allow a redirect when the type is standard, crypto terms match, the name or symbol is in the first sentence and the title is free | **VERIFIED as safe**: the same checks follow the redirect check in the code (`:74-80`), so dropping only the redirect refusal keeps every other guard | | SPEC-A AC-A8 |

### N1.3 attention_discovery (directive 1.3)

| Id | Directive claim | Verdict | Evidence | SPEC |
|---|---|---|---|---|
| C-1.3a | One failure on one venue gives an opaque `partial_venue_failure` | **VERIFIED** | `supervisor_adapters.py:545-570` | SPEC-A AC-A10 |
| C-1.3b | `RETRY_SECONDS = 3600` forces hourly retries | **PARTLY**: `RETRY_SECONDS` drives only the legacy worker [REPO `spot_volume_refresh.py:96-101`]. Under the supervisor, a warning gets the supervisor's back-off: 60 s, doubling, capped at 3,600 s [REPO `freshness_supervisor.py:38-39`, `:1078-1093`], so retries settle at hourly. The same branch honours a `next_attempt_utc` set by the job (`:1085-1087`), which is the hook for a daily retry | | SPEC-A AC-A12 |
| C-1.3c | An unpinned IPv6 transport stalls (the 06/07-12 chain-growth fix) | **PARTLY**: the precedent is real (`httpx.HTTPTransport(local_address="0.0.0.0")` at `snapshot_chain_growth.py:110`, `growthepie_adapter.py:147`, `l2beat_adapter.py:98`), but no log shows an IPv6 stall for these venues. Pinning is cheap and consistent | [HIST 8236ab7 07-12-26] | SPEC-A AC-A11 |
| C-1.3d | Per-coin DefiLlama fee polling makes 100+ calls | **PARTLY**: the protocol and chain directory is cached for 6 hours; a coin's choice is pinned in `defillama_map.json`, and "no protocol" is remembered there; after that each DeFi coin costs about one fees call a day. A bulk switch would change what the series means (N1.5) | `defillama.py`; `spot_volume_refresh.py:42` | QA-1 |
| C-1.3e | Kraken bursts, XBT/XDG names, digit prefixes | **PARTLY**: bursts, yes (RC-2). Kraken's `pair={sym}USD` with BTC or DOGE returns "Unknown asset pair", which the code reads as *not listed*, a silent fact, not a failure [REPO `spot_volume.py:91`] | | SPEC-A AC-A13 |
| C-1.3f | Coinbase 400 versus 404 misclassification | **UNVERIFIED**: the code treats only 404 as not listed [REPO `spot_volume.py:74`]; the candles page lists no 400 or 404 meaning [WEB OW-6] | | SPEC-A AC-A13 and probe OP-3 |
| C-1.3g | Binance 400, 429 and 451 handling | **PARTLY**: 400 with code -1121 is not listed [REPO `spot_volume.py:61`]; 429 and 451 fall into the generic failure | | SPEC-A AC-A13 |
| C-1.3h | One quirky coin on a secondary venue loops hourly full-universe retries | **PARTLY**: a pass skips coins whose newest day is at least yesterday [REPO `spot_volume_refresh.py:77`], so a retry re-fetches only the missing coins, not the universe. But facts are counted and never stored (re-fetched on every pass, `:89`), and one permanent coin failure keeps the dataset in warning, so the back-off retries every hour | | SPEC-A AC-A12 |
| C-1.3i | Write `_status/spot_volume_last_run.json` and name the venue in the reason | **VERIFIED missing**: the last result lives only in memory [REPO `spot_volume_refresh.py:198-213`] | | SPEC-A AC-A10 |
| RC-2 | (not in the directive) The job overrides venue pacing | **new** | above | SPEC-A AC-A11 |
| RC-7 | (not in the directive) From 04-12 to 07-12 the job also refused redirects | **new** [HIST d30ab70, 5e9b7ee: `follow_redirects=False`] | a redirect then counted as a failure [INF] | history note only |

### N1.4 Google Trends (directive 1.4)

| Id | Directive claim | Verdict | Evidence | SPEC |
|---|---|---|---|---|
| C-1.4a | pytrends 4.9.2 was archived on 17-04-25 and hits undocumented 429s | **PARTLY (secondary source)**: archived in April 2025, and Google answers with 429 "aggressively and unpredictably per IP" [WEB OW-7]; the exact day and the version number are [DIR] | | context only |
| C-1.4b | Its built-in `retries=` crashes on urllib3 2.x | **UNVERIFIED** here [DIR]; the repo's own Trends client does not rely on it (PLAN checks) | | PL-A4 |
| C-1.4c | New coins lack 60 days of overlap for the correlation check | **PARTLY**: `identity_min_days: 60` applies to the 07:40 resolver's Trends identity check, not to V6 | `coin_onboarding.json` | context only |
| C-1.4d | Unconfirmed Trends holds a coin 7 days, then `needs_naming` with no Approve button; both block | **VERIFIED, and worse** (RC-1): V6 can never confirm a new coin | `llm_onboarding_run.py:253-274`; `llm_onboarding_store.py` BLOCKING | SPEC-A AC-A5, AC-A6, AC-A7 |
| C-1.4e | Respect D-30 and the 23-coin ambiguous list | **VERIFIED as compatible**: the static checks (`trends_static`, `:107`) stay; only the hold goes | | SPEC-A AC-A5 |
| RC-8 | (not in the directive) V6 ignores names the overlay or the resolver already hold | **new**: only `owner_trends` (the owner's file) counts as decided [REPO `llm_onboarding_validate.py:203`] | | SPEC-A AC-A5 |

### N1.5 DefiLlama: per coin today, bulk in the directive

- **Today** [REPO `defillama.py`]: per coin, the protocol and chain directory (`/protocols`, `/v2/chains`) is cached for 6 hours; up to 4 protocol candidates and a chain are tried once; the choice, or "no protocol", is pinned in `attention/defillama_map.json`; the daily series comes from `/summary/fees/{slug}` or `/overview/fees/{chain}`, which return the protocol's own daily history, so a new coin is backfilled. A 4xx gives an empty series and a 5xx raises. The module's invariant is that a coin never switches series halfway.
- **Bulk** (the directive's `/protocols`, `/overview/fees`, `/overview/dexs`, `/stablecoins`): one call returns every protocol's current totals (24 hours, 7 days and changes) [INF from the endpoint names; response shapes not read in this session, PLAN probe]. A daily series built from bulk snapshots starts on the switch day and has no backfill, so mixing it with the per-protocol history would break the invariant above.
- **Cost today** [INF]: about one fees call a day per DeFi coin after the first resolution, not 100+, because non-DeFi coins are pinned as "no protocol". The per-coin path's real problem is pacing (0.3 s declared, cut by RC-2) and failure handling (N1.3), which slice A fixes.
- **Conclusion**: the bulk snapshots are new metrics (fees and DEX volume across all protocols, stablecoin supply) that belong with the program's `defillama` slot ("existing + 4" calls a day, program SPEC B6), that is slice C. Moving the existing series to bulk is a series migration with a new source id or a versioned series, not a live fix. Owner question QA-1.

---

## N2. The eight flaws (directive Part 2)

| Id | Directive flaw | Verdict | Evidence | Where the SPEC takes it |
|---|---|---|---|---|
| FL-1 | Hard reset: one day at #101 resets probation to 0 | **VERIFIED** | `coin_ledger.py:129`; [TEST `test_thirteen_days_then_drop_stays_watching_and_resets`, `test_drop_and_return_restarts_the_count`]; standing decision D-31 says "14 consecutive top-100 days". GV-2: today such a coin joins on day 28; under the rolling rule on day 12 | SPEC-B AC-B1 (the directive supersedes D-31's entry rule) |
| FL-2 | Shadow leak: day-1 top-100 coins reach Discovery and Pair Trading | **VERIFIED, by design** | gating only in enforce [REPO `discovery.py:447`, `universe_classes.py:116`]; the pair list is the Discovery eligible list [REPO `pair_trading/universe.py:1-5`, `:50-61`]; such a coin shows no pair data until it has a registry entry | SPEC-B AC-B14, AC-B15 (enforce after the gates) |
| FL-3 | `unknown` class is a permanent dead end that needs a repo edit | **PARTLY**: not permanent, since the 07:40 refresh retries unknown coins, watching first, at most `classify_max_coins_per_run` a run, stopping at the first 429 [REPO `refresh_attention.py:536-566`]; but a coin that stays unknown never reaches the model (`eligible()` needs `normal`, `:399`) and only `confirmed_classes` in the committed `coin_onboarding.json` fixes it: **the manual edit is VERIFIED** | `coin_class.py` (an empty or failed category list gives unknown) | SPEC-B AC-B6 |
| FL-4 | Resolvers gate on Wikipedia and Trends and miss the $0 metadata | **PARTLY**: Wikipedia and Trends do not gate eligibility (CONTRADICTED); Trends does hold after the model (RC-1). Missing metadata VERIFIED for DEX contract, GitHub repo and matcher profile; the DefiLlama slug already exists in `defillama_map.json` (CONTRADICTED). `fetch_coin_detail` keeps only categories, name, `asset_platform_id` and description [REPO `coingecko_attention.py:187-206`], so contracts and repo links are dropped today | | SPEC-B AC-B7, AC-B12 |
| FL-5 | Tradeability ignores Bybit and admits Hyperliquid-only coins with no approved bar venue | **VERIFIED**; the directive's fix is **PARTLY** enough: adding Bybit covers Bybit-only coins, but a Hyperliquid-only coin still counts as tradeable and still has no approved bar venue, because `hyperliquid-perp` is pending and has no bar fetcher. Also: no Binance list is stored, so Binance proves nothing today [REPO `tradeable_markets.py:22-23`, `:38`] | `sources.json`; `collector.py` (`DEFAULT_FETCHERS`) | SPEC-B AC-B11, AC-B7 warning, QB-4; supersedes the 26-10-26 owner rule (Binance and Hyperliquid) |
| FL-6 | No `/status`, `/requeue`, `/pause`, `/resume` | **CONTRADICTED**: all four exist (Key Fact 12). The real gaps: `/status` content, and `/requeue` leaves the old record open: it makes the coin eligible by ignoring older records [REPO `llm_onboarding_run.py:401-404`], but the sweep still re-checks the old held record and turns it into `needs_naming` with an alert [REPO `:237-238`, `:265-274`], and RC-1 holds the new proposal again | | SPEC-A AC-A3, AC-A17 |
| FL-7 | A Telegram-approved coin enters /pair-trading dead until a repo edit and a PR | **VERIFIED** (Key Facts 8 and 9). The committed-registry test pins the committed file (76 coins, 421 verified and 29 unverified rows) [TEST `test_committed_registry_is_the_owner_reviewed_probe_proposal`]; the autouse fixture already points the overlay root at a temporary folder for every test [REPO `api/tests/conftest.py:42`], so an empty overlay keeps that test unchanged | | SPEC-B AC-B4, AC-B8 |
| FL-8 | No pre-warmed history gives a +7.01% jump; no PIT universe ledger | **PARTLY**: the +7.01% is the program RESEARCH's own golden vector V-10 (six coins at 10 on both days, a coin joins at 4.206: naive change +7.01%, matched change 0.00%), a property of the naive formula that the program already removes with the matched cohort (program FR-22, AC-12). Backfill sources (Trends, Wikipedia pageviews, exchange volume, DefiLlama) fetch history when a coin is added, so they have no cold start; only forward-only sources (the slice C streams) start empty. Today the 07:40 refresh collects rank 1-100 plus *members* up to the exit band [REPO `refresh_attention.py:161-185`], so a watching coin at 101-120 is not collected. No point-in-time record of states exists: snapshots keep 14 days [REPO `universe_store.py:15`, `:36`], the onboarding store keeps an append-only log of ledger events, and the D-24 records list scored coins only (program RESEARCH R9.2) | | SPEC-B AC-B12, AC-B13; program B17 (matched cohort) |

---

## N3. Corrections to the directive (what would break or mislead if taken literally)

| Id | Directive text | Fact | What the SPEC says instead |
|---|---|---|---|
| CX-1 | "[Approve All] ... Within 60 seconds ... `mysite-pair-collector` begins pulling bars" | The collector re-reads the registry on every sweep; the 1-minute sweep runs every 300 s, 15-minute every 900 s, hourly every 3,600 s, daily at 00:05 UTC; a new series starts 1,000 bars back and backfill fills the rest at low priority [REPO `collector.py:12-17`, `:50-52`] | /narrative places the coin at its next read; the first 1-minute bars arrive at the next sweep, within 5 minutes; backfill follows |
| CX-2 | "Retain all historical OHLCV bars" for inactive coins | Retention is an owner decision (D-PT-4): 1m 31 days, 15m 90 days, 1h 730 days, 1d kept [REPO `bar_store.py:47-50` (`RETENTION` at `:49`)]; the daily prune enforces it | Stored bars are kept within that retention; daily bars are kept for good |
| CX-3 | "Require venue mid-price within 1.5% of CoinGecko USD price" | The reviewed rules (REF 5) verify spot by venue listing plus CoinGecko's own ticker mapping (rule 2), perps by the venue's index constituents and a multiplier within 0.5% (rule 9), Hyperliquid by price consistency within 1% (rule 10) [REPO `pair_trading_identity_probe.py:20-35`]; there is no CoinGecko price check | QB-3: keep REF 5 for verification; show the CoinGecko price difference as information |
| CX-4 | "Expand `TRACKED_VENUES` ... so Discovery tradeability and Pair Trading bar venues align" | Alignment also needs the lists: no Binance or Bybit list is written today | SPEC-B AC-B11 adds daily lists |
| CX-5 | Pre-spec item 4 and gate 3 name `api/analytics/pair_trading/collection.py` | That file is the read-only /collection view; collection runs in `api/data/pair_trading/collector.py` | Gate 3 is proven on the collector and shown on /collection |
| CX-6 | Pre-merge: `api/tests/data/pair_trading api/tests/analytics/pair_trading` | Neither exists; pair tests are in `api/tests/pair_trading/` | The SPECs list the corrected command |
| CX-7 | `mindshare.py`, `entity_matcher.py`, `calibration.py` as existing files | `mindshare.py` is `api/analytics/narrative/mindshare.py`; the other two do not exist yet | Program SPEC B17 |
| CX-8 | "/requeue clears BLOCKING states (failed, rejected, needs_naming)" | It does not clear them; it hides older records from `eligible()` | SPEC-A AC-A17: requeue closes the open record |
| CX-9 | Slice A acceptance: "clears the 12-06 `partial_venue_failure` warning" | A code change cannot promise a venue answer; it can promise a named reason and the right retry | SPEC-A AC-A10 to AC-A13 plus the Hybrid AC-A15 |
| CX-10 | Comments or names in `llm_*` modules that mention Git (for example "zero Git") | A guard fails any `llm_*.py` file that contains the word git [REPO `test_freshness_coverage_guards.py:435-444`] | Constraint in both SPECs |
| CX-11 | Wikimedia "200 requests a minute" and a `ratelimited` body | Not on the provider pages (C-1.2c, C-1.2d) | Pacing as a margin plus an hourly cap setting and shape checks |
| CX-12 | Monid Reddit "Arctic Shift fallback", Trends "4+1 anchor batching", named context buckets, keyed collectors at 07:20 | Each meets a standing decision or a research finding (N5) | Program SPEC Q6, Q7, Q8 and Q12 notes |

---

## N4. Redesign facts (directive Part 3)

### N4.1 Rolling probation: golden vectors [MATH]

Rule as specified (SPEC-B AC-B1): over the coin's last 14 snapshots, at least 11 at rank 105 or better, none above 120 and none absent, the snapshots span at least 12 calendar days counted inclusively from the oldest to the newest, and today's rank is 105 or better. Current rule: 14 consecutive snapshots at rank 100 or better [REPO `coin_ledger.py:128-135`]. Script: stdlib Python, one snapshot a day from 01-12-26 unless stated.

| Id | Ranks, day 1 onwards | Today | Rolling rule |
|---|---|---|---|
| GV-1 | 99, 101, 98, 103, 100, 97, 102, 99, 104, 98, 101, 96, 99, 97 (boundary climber) | never within 14 days | member on day 12 |
| GV-2 | 90 for 13 days, 101 on day 14, then 90 | member on day 28 | member on day 12 |
| GV-3 | 80, 70, 65, 72, 90, 110, 130, absent (8-day hype fade) | never | never |
| GV-4 | 100, 106, 99, 108, 98, 97, 112, 96, 95, 94, 93, 92, 91, 90 | never within 14 days | member on day 14 (11 of 14 at 105 or better) |
| GV-5 | 90, 90, 121, then 90 | member on day 17 | member on day 17 (the 121 must leave the window) |
| GV-6 | 90 x4, absent on day 5, then 90 | member on day 19 | member on day 19 (absent counts as above 120) |
| GV-7 | 95 on days 1-6 and 9-14, no snapshot on days 7-8 (PC off) | member at the 14th snapshot, day 16 | member at the 11th snapshot, day 13 (span 13 days) |

What this changes for the owner: the shortest probation drops from 14 to 12 days (the span rule), a coin that wobbles just outside the top 100 can join, and a coin that touches rank 121 or drops out once still waits for that day to leave the window, as today.

### N4.2 Exit and history

- Members become `inactive` after `exit_days` (7) consecutive snapshots outside the exit band (120) [REPO `coin_ledger.py:136-140`]. A returning inactive coin restarts as watching [REPO `:141-142`]. A watching coin outside the band for 7 snapshots is deleted from the ledger [REPO `:130-131`]: the rolling design keeps this, but SPEC-B records the removal as `dropped` in the point-in-time record so nothing disappears from history.
- "130 for established members" has no definition in the directive (QB-1).
- The collector does not look at the universe (Key Fact 9), so "stop polling after a 24-hour grace" needs a selection rule; references (`usdt-usd`, `usdc-usd`) are a separate block and stay (`collector.py:147`).

### N4.3 Day-1 work while a coin is watching

- **Backfill sources**: today watching coins at rank 1-100 are collected; 101-120 are not (FL-8). SPEC-B widens the 07:40 rows to watching coins up to the exit band.
- **Class**: the 07:40 refresh already retries unknown classes, watching first [REPO `refresh_attention.py:536-566`]; the directive's "3 daily retries on 429" becomes a setting; what is new is the Telegram buttons at graduation.
- **Pair markets**: the identity probe v2 reads Binance spot and USD-M `exchangeInfo`, Bybit `instruments-info`, Hyperliquid `meta`, CoinGecko tickers per exchange, then index constituents and one burst of price reads [REPO `pair_trading_identity_probe.py:3-10`]; every host is checked against `sources.json` first [REPO `:12-14`]. The identity hosts (`binance-spot-instruments`, `binance-usdm-instruments`, `bybit-instruments`, `hyperliquid-meta`, `coingecko-coin-detail`) are approved for collect, so the probe can verify Hyperliquid rows even while `hyperliquid-perp` bars are pending [REPO `sources.json`]. The CoinGecko tickers reads need the Demo key, which the attention launcher loads, so the probe belongs in the 07:40 refresh, not in the bot (PL-B2).
- **$0 metadata**: CoinGecko lists contracts (`platforms`) and repo links (`links.repos_url.github`), which `fetch_coin_detail` drops today (FL-4). DEX verification (DexScreener) and the Electric Capital repo match are new sources; SPEC-B keeps the CoinGecko values as *unverified* candidates on the card and leaves verification to slice C (PL-B5).
- **Entity matcher**: does not exist; slice C.

### N4.4 The two overlays

| | Pair identity (`pair_identity.json`, `llm-approved-pair-identity-v1`) | Coin metadata (`coin_metadata.json`, `llm-approved-coin-metadata-v1`) |
|---|---|---|
| Written by | `[Approve All]`, inside the existing all-or-nothing apply (fixed file order, sha256 before and after, restore on failure) [REPO `llm_onboarding_overlay.py:35`, `:355`] | `[Approve All]`, class buttons, `[Reject / Exclude]` |
| Read by | `identity.load_registry()` on the default path only; an explicit `PAIR_TRADING_IDENTITY_PATH` bypasses it [REPO `identity.py:28-29`, `:75-81`] | `coin_class.resolve()` after the owner lists and the repo's confirmed classes, before the automatic class; Discovery's onboarding view; later the slice C collectors |
| Merge rule | committed rows win for the same (coin, source, market); the overlay adds coins and rows only; `alt_ids` and `lineage` stay committed-only | the repo's `confirmed_classes` and owner lists win; the overlay adds confirmations, exclusions and metadata |
| Reload | `read_approved` keyed on (mtime_ns, size), last valid copy on a bad file [REPO `:206`] | same |
| Tests | the autouse fixture isolates the root [REPO `api/tests/conftest.py:42`]; the root must be outside the checkout [REPO guard `test_freshness_coverage_guards.py:500`] | same |

### N4.5 Card, callbacks and commands

- Callback data today: `nl:<action>:<10 hex id>:<4 hex nonce>[:<arg>]`, action 1-2 letters, argument up to 4 characters [REPO `llm_onboarding_telegram.py:33`]: at most 27 bytes, under Telegram's 64-byte limit [DIR]. Four buttons plus class buttons fit as new 1-2 letter actions.
- The proposal keyboard today has Approve and Reject (reason picker) [REPO `:80-81`, `:178`, `:195`].
- Quiet hours and the 08:00 delivery already exist [REPO `llm_onboarding_run.py:149-156`; `llm_onboarding_settings.py:75`].
- Commands exist (Key Fact 12).

### N4.6 Cutover gates (shadow to enforce)

| Gate | Directive | Checkable by the bot? |
|---|---|---|
| 1 | Rolling probation live and tested | yes: the ledger settings carry the rule version |
| 2 | Coin metadata overlay and Telegram class resolution live, 0 valid coins stuck unclassified | yes: count members with class unknown for more than N days |
| 3 | Pair identity overlay live in the loader and seen by collection | yes: an approved overlay row has bars in the store |
| 4 | Three tracked venues, and the owner has decided on `hyperliquid-perp` | partly: the venue part yes; the owner's decision is a recorded answer (QB-4) |

The flip itself edits a committed file (`coin_onboarding.json`) once: one-time setup under the mandate (QB-5).

---

## N5. Synergy facts (directive Part 4) and the program SPEC delta

The directive's Part 4 restates the program blueprint with changes. Each row says what the program SPEC v2 already has and what v2.1 must do.

| Directive item | Program SPEC v2 | Finding | v2.1 action |
|---|---|---|---|
| PIT universe `universe_pit/{date}.parquet` with `data_day` and `first_seen_utc` | R9.2 uses the D-24 frozen records | The record cannot be recreated later, and slice B already changes membership | Starts in slice B (AC-B13); calibration reads it (B17); parquet must go through `cache._atomic_to_parquet` (raw-write guard) |
| Daily table, `A_eff = U(1 - C3)`, Laplace k = 5, `low-breadth` | FR on effective voices, k per source, breadth floor (B5, B6) | Same formulas; the directive's `B_min` (8 authors, 3 channels) matches B6's floors | Note only |
| Dual Mindshare views (1/M split; equal-weight mean of ln(1 + A_eff)) | already required: FR-22 and AC-12 (fractional and capital-neutral, golden values V-08) | Same design | No change; the directive confirms it (Owner Decisions) |
| Matched-cohort chained deltas, pre-warmed history | already required: change over coins present on both days (FR-22, F-8, V-10: naive +7.01%, matched 0.00%); watching coins are matched but not scored (AC-5) | Slice B adds the backfill-source collection for watching coins at rank 101-120 (AC-B12) | B17 cross-reference only |
| `participation_breadth`, `coverage_ratio`, winsorised mean and median | breadth and coverage already required (FR-24, AC-11); FR-22 uses a skip-missing mean | The winsorised mean and the median are new; numbers, so D-2 holds | B17 adds them next to the FR-22 shares |
| Weights v4 table | B6, same weights | Ids differ: `dexscreener_breadth`, `perp_positioning`, `defillama_fundamentals`, `github_dev_human`, `discourse_rss_hn`, `reddit_streams`, `trends_anchored`, `youtube_tiktok_retail`, `farcaster_builders`, `wikipedia_pageviews`; `perp_positioning` is taken by the perp domain [program G-11] | PL-1 keeps the program ids, with the directive's names as aliases in the docs |
| DexScreener "300 req/min keyless" | BC-10: 60 a minute confirmed for some endpoints; tokens limit unconfirmed | Unchanged | Design at 60 a minute until probe P-05 |
| Neynar "10M credits/mo" | BC-09: partly verified, conflicting | Unchanged | Note on BC-09 |
| CryptoPanic RSS | BC-34: the API is not usable | RSS terms unchecked | Note; owner probe before use |
| Reddit 6 with Arctic Shift fallback | Q6 (A: skip Reddit), D-32 declines archives, guard 12 | Conflict with D-32 | Q6 note: the fallback needs an explicit change to D-32 |
| Trends 4+1 anchor batching | Q7 (A: one request per coin), D-30, BC-06 | Batching rescales low-interest coins toward zero | Q7 note: the directive prefers B; research still recommends A |
| `prior_7d_btc_excess_bucket` with names "quiet/drawdown", "moderate", "extended" | Q8 (A: numbers with ranges), D-2 | Named buckets read as verdicts | Q8 note: keep the column, drop the names |
| Monid slots 04:10-07:10 as tasks; keyed sources at 07:20 | Q12 (A: supervisor night slots, separate key file), BC-26, G-35 | Attention keys load only in the attention launcher | Q12 note |
| Calibration weekly (`mysite-attention-calibration`), offline compute with provenance (ADR-8 pattern) | PL-10: on demand and on reminder dates | Weekly is cheap; the 18-01-27 and 18-04-27 reviews stay | PL-10 updated |
| Profiles `v4_live`, `v4_challenger_bayes`, `v4_equal_weight`, `v4_early_only` | R9.7 (live, v4 prior, candidate, equal weight) | `v4_live` assumes v4 is live; Q3 A starts v4 in shadow | PL-9 updated: map the four onto Q3's answer |
| Weight approval as a Telegram diff table | Q13 (A: a pull request) | The mandate makes every recurring decision a Telegram decision | Q13 recommendation flips to Telegram with a versioned PC-local weights overlay |
| Read-only `GET /api/narrative/calibration` and the chart status component | Q9 (A: read-only table plus one Telegram note) | Compatible | Q9 A wording adds the diff table |
| Coin-to-contract and coin-to-repo maps | PL-11: pinned map files, reviewed as diffs | Mandate: no repo edits for new coins | PL-11: entries in the coin metadata overlay, approved on the card |
| `fetch_side` and `_check_wiring()` PC-only | discovery config has `fetch_side`; `_check_wiring` still knows a GitHub side [REPO `discovery.py:147`, `:166-191`] | D-36 moved collection to the PC on 07-12-26 [HIST 2846b06] | B17: retire the GitHub side in the config check |
| `stats.bh_adjust()` for BH-FDR | PL-10: libraries already in the API | `bh_adjust` takes pair results [REPO `cointegration/stats.py:233`] | Note: reuse needs a thin adapter |

---

## Library/API Findings

| Provider | What the code calls | Limit and status | Key | What the SPECs use |
|---|---|---|---|---|
| Wikimedia page summary (`en.wikipedia.org/api/rest_v1/page/summary/<title>`) | `onboarding_sources.fetch_wiki_page`, redirects followed, **no pacer**, 429 gives "capped" [REPO `onboarding_sources.py:130-151`] | 2026 global limits, phased in March and April 2026: 500 an hour unidentified, "low" for User-Agent-only, 10,000 an hour authenticated; 429 or 503 with Retry-After; 3 or fewer concurrent requests recommended; "subject to experimentation and change" [WEB OW-2]; numbers still being finalised on 02-03-26 [WEB OW-1] | none (authentication would need an OAuth 2.0 token: out of scope) | shared pacer at 0.5 s, Retry-After honoured, an hourly cap setting, shape check (AC-A9) |
| Wikimedia pageviews (`wikimedia.org/api/rest_v1/metrics/pageviews/per-article/...`) | `wikipedia.fetch_series`, 100-day lookback, sequential through `PACER`, 3 retries on 429 honouring Retry-After up to 30 s [REPO `wikipedia.py:12-45`; `http_retry.py:58-85`] | "no fixed limit"; "wait for each request to finish before sending another"; an identifying User-Agent is required [WEB OW-3] | none | pacing 0.5 s (AC-A9); the repo's User-Agent already carries a contact URL [REPO `wikipedia.py:24-25`] |
| Kraken public OHLC | `spot_volume` with `pair=<SYM>USD`, pace 1.2 s [REPO `spot_volume.py:26`, `:85-95`] | limited by IP and pair; "calling the public endpoints at a frequency of 1 per second ... could cause the calls to be rate limited" [WEB OW-4]; safe delay 1 s for OHLC; 720 candles per call [WEB OW-5]; documented errors include `EAPI:Rate limit exceeded` and `EService: Throttled` [WEB OW-8] | none | never pace below 1 s (AC-A11); BTC and DOGE named XBT and XDG (AC-A13) |
| Coinbase Exchange candles (`/products/<SYM>-USD/candles`) | pace 0.2 s; only 404 is "not listed" [REPO `spot_volume.py:26`, `:74`] | at most 300 candles a request; the page documents no meaning for 400 or 404 [WEB OW-6] | none | 400 stays a named failure until probe OP-3 shows what it means (AC-A13) |
| Binance spot klines | pace 0.1 s; 400 with code -1121 is "not listed" [REPO `spot_volume.py:61`] | 429 and 418 are rate-limit and ban signals (program RESEARCH BC-11); 451 is a location block [DIR] | none | 429 and 418 stop the venue for the run; 451 is a venue-level block (AC-A13) |
| Bybit `instruments-info`, Hyperliquid `meta` and `metaAndAssetCtxs`, Binance `exchangeInfo` | identity probe v2 only, behind the `sources.json` host gate [REPO `pair_trading_identity_probe.py:3-14`] | identity hosts approved for collect on 17-11-26 [REPO `sources.json`] | none | daily venue lists and pair-market proposals (AC-B5, AC-B11) |
| DefiLlama | per-coin fees series; directory cached 6 hours [REPO `defillama.py`] | keyless; bulk response shapes not read here [INF] | none | per-coin path kept in slice A; bulk in slice C (QA-1) |
| CoinGecko `/coins/{id}` | `fetch_coin_detail` keeps categories, name, platform id, description [REPO `coingecko_attention.py:187-206`] | Demo key, 100 a minute and 10,000 a month (program B6); `platforms` and `links.repos_url` are in the same answer [INF; PLAN checks a recorded fixture] | Demo key (attention launcher) | keep contracts and repo links as unverified candidates (AC-B12) |
| Google Trends (pytrends) | the owner's campaign tooling and the 07:40 Trends source | archived in April 2025; 429s per IP [WEB OW-7] | none | optional enrichment only (AC-A5) |
| Telegram Bot API | `sendMessage`, inline keyboards, callback data in the `nl:` format [REPO `llm_onboarding_telegram.py:33`] | callback data at most 64 bytes, message text at most 4,096 characters [DIR, Bot API limits not re-read] | bot token (launcher) | card fits both limits (AC-B7) |

---

## Test Gap Analysis

**Existing tests that pin behaviour the follow-up changes.** Each must be rewritten in the same change, never deleted without a replacement (vc-test-coverage-plan rule).

| Test | Pins | Change | Slice |
|---|---|---|---|
| `api/tests/data/attention/test_coin_ledger.py::test_thirteen_days_then_drop_stays_watching_and_resets` | the hard reset | becomes GV-2 (member on day 12) | B |
| `test_coin_ledger.py::test_drop_and_return_restarts_the_count` | the hard reset | becomes GV-5 and GV-6 | B |
| `test_coin_ledger.py::test_watching_coin_is_removed_after_exit_days_outside_the_band` | removal | keeps removal, adds the `dropped` history record | B |
| `test_llm_onboarding_bot_loop.py::test_trends_verdict_reads_campaign_file` | the fake `"verdict": "use-term"` | uses the real stored vocabulary (OI-1) | A |
| `test_llm_onboarding_bot_loop.py::test_daily_tick_runs_once_per_brussels_day` | the midnight pass | pass after today's ledger, fallback time | A |
| `test_llm_onboarding_run.py::test_held_recheck_then_needs_naming` | the 7-day hold | no hold; migration of old held records | A |
| `test_llm_onboarding_validate.py::test_trends_duplicate_or_invalid_or_unverified_is_held` | V6 holds | V6 marks the Trends part optional and delivers | A |
| `test_llm_onboarding_validate.py::test_wikipedia_failures_drop_the_part` | V7 drops | kept, plus the golden page cases | A |
| `test_onboarding_resolver.py::test_wikipedia_refusals_wait_for_the_owner` | pending waits for a hand edit | explicit state, never a wait; redirect rule | A |
| `test_llm_onboarding_telegram.py::test_commands_status_pause_resume_requeue` | command set | extended content; requeue closes the record | A |
| `api/tests/pair_trading/test_identity.py::test_committed_registry_is_the_owner_reviewed_probe_proposal` | the committed registry | **must stay unchanged and green** | B |
| `api/tests/pair_trading/test_universe_parity.py` | pair list equals Discovery's | extended to enforce mode and overlays | B |
| `api/tests/data/test_spot_volume.py::test_next_run_is_the_next_daily_slot_or_an_hour_after_a_failure` | the legacy worker's schedule | unchanged (the supervisor path is separate) | A |
| `api/tests/deploy/test_llm_deploy_shape.py` | the launcher line | unchanged | A |
| `api/tests/tooling_guards/test_freshness_coverage_guards.py` | git word in `llm_*`, `deny_network` in `test_llm_*`, overlay root outside the checkout, raw atomic writes, Telegram host | unchanged; the overlay root check covers the two new files | A, B |

**Gaps (no test today).**

1. No test forces each skip branch and expects a named key (RC-5).
2. No test feeds V6 the campaign file's real vocabulary (RC-1).
3. No test checks the job's pauses against the venues' declared paces (RC-2).
4. No test covers the pass time relative to the ledger day, or an exception inside the pass (RC-3).
5. No test checks that the bot writes a log file, or that keys are redacted in it (RC-4).
6. No recorded page fixtures for a disambiguated title or a redirect (RC-6).
7. Page summaries are not paced, and nothing tests their pacing.
8. Nothing tests that a "not listed" fact is remembered (C-1.3h) or that a coin-level failure waits for the next day.
9. No test of the collector's selection against universe state (Key Fact 9).
10. No identity overlay merge test; no all-or-nothing apply test that includes pair rows; no point-in-time writer test (all new).

## Infra Improvement Suggestions

| Id | Suggestion | Used by |
|---|---|---|
| OI-1 | A campaign-file fixture builder that writes records exactly as the campaign tooling stores them (interest verdicts, outcomes with suffixes), so Trends tests can no longer pass on an invented vocabulary | AC-A5, AC-A6 |
| OI-2 | A scripted fake venue transport: per venue and symbol, a sequence of answers (200 with rows, 400 with code -1121, 404, 429, Kraken error strings, timeouts) plus a recording sleep, shared by the venue and adapter tests | AC-A10 to AC-A13 |
| OI-3 | A branch-map guard: walk the daily pass's source with `ast` and fail when a `continue` or early `return` in a pass stage has no skip key next to it, so new branches cannot go silent | AC-A1 |
| OI-4 | A ledger golden harness: feed (date, rank) sequences and assert the state per day (GV-1 to GV-7) | AC-B1, AC-B2 |
| OI-5 | An identity overlay fixture: a three-coin committed registry plus an overlay document; checks merge, precedence, reload on change and the explicit-path bypass | AC-B4 |
| OI-6 | The Telegram fake extended to render a card and press a button by action code, recording edits | AC-A3, AC-B6 to AC-B9 |
| OI-7 | A Brussels clock fixture that crosses midnight and both DST changes (CET and CEST) | AC-A14 |
| OI-8 | A fake ledger reader for collector selection tests | AC-B3 |

---

## N6. Test scenarios by strategy

**Fully-Automated** (pytest, fakes only, `deny_network` in every `test_llm_*` module):

| Id | Scenario | Extends |
|---|---|---|
| OT-01 | Each of the 29 branches is forced once; the pass record holds exactly that key and the per-candidate entry | `test_llm_onboarding_run.py` |
| OT-02 | The branch-map guard fails on a fixture module with a silent `continue` | new guard test (OI-3) |
| OT-03 | The bot writes one summary line per pass to its own file under a temporary folder; a fake key in a message is redacted | `test_llm_onboarding_bot_loop.py` |
| OT-04 | `/status` renders pass time, outcome, top skip keys, held and failed coins with reasons, venue health and universe counts | `test_llm_onboarding_telegram.py` |
| OT-05 | Digest line present when created is 0 and something is stuck; absent otherwise | `api/tests/data/test_telegram_notifier.py` (the digest is built in `telegram_notifier.py:631` and sent by the supervisor, `freshness_supervisor.py:748`) |
| OT-06 | V6 with a realistic campaign file: an unconfirmed name is delivered as optional and not applied; a confirmed name (selector says use-term or use-topic) is applied; the ambiguous list still needs the owner-approved term | `test_llm_onboarding_validate.py` |
| OT-07 | Stored held and needs-naming records are re-proposed once by the first pass; none remain in those states | `test_llm_onboarding_run.py` |
| OT-08 | Wikipedia golden cases: disambiguated title passes on the coin name; redirect to a crypto article passes; disambiguation page and non-crypto article fail with reasons; missing page gives `no-article`; resolver and V7 agree | `test_onboarding_resolver.py`, `test_llm_onboarding_validate.py` |
| OT-09 | Pacer: consecutive Wikimedia calls of both kinds are at least 0.5 s apart on a fake clock; Retry-After respected; a 200 without the expected shape is `unavailable` | `api/tests/data/attention/test_wikipedia.py` |
| OT-10 | Adapter with scripted venues: the status file holds per-venue counts and samples; the reason names the venue and count | adapter tests |
| OT-11 | Recorded sleeps are never below each venue's declared pace; the client uses an IPv4 transport | adapter tests |
| OT-12 | A "not listed" fact is stored for the day and not fetched again; a coin-level failure sets the next attempt to the next daily slot; a whole-venue outage keeps the back-off | adapter and supervisor tests |
| OT-13 | Answer-class table per venue, including Kraken XBT and XDG | `api/tests/data/test_spot_volume.py` |
| OT-14 | The pass waits for today's ledger; after the fallback time it runs with `ledger_stale`; an exception is recorded once and retried at most once later that day | `test_llm_onboarding_bot_loop.py` |
| OT-15 | `/requeue` closes the open record as requeued and the coin is proposed at the next pass | `test_llm_onboarding_telegram.py` |
| OT-16 | Ledger golden vectors GV-1 to GV-7 and the exit rule | `test_coin_ledger.py` |
| OT-17 | Identity overlay merge, precedence, reload and bypass; the committed-registry test untouched | `api/tests/pair_trading/test_identity.py` |
| OT-18 | Collector selection excludes coins inactive for more than a day and keeps references | `api/tests/pair_trading/` collector tests |
| OT-19 | Probe rules on recorded venue fixtures: rule 2, 9, 10 and 11 outcomes and the multiplier flag; price difference reported, not used to verify (QB-3 A) | `api/tests/pair_trading/test_identity_probe.py` |
| OT-20 | Card golden text, under 4,096 characters, every callback under 64 bytes | `test_llm_onboarding_telegram.py` |
| OT-21 | `[Approve All]` with an injected failure in each file restores all files and ends `failed` with one alert | `test_llm_onboarding_overlay.py` |
| OT-22 | Buttons: edit keeps markets; narrative-only skips pair rows; reject and exclude write the reason and the class exclusion | `test_llm_onboarding_telegram.py` |
| OT-23 | Tradeability with three venue lists, missing or stale lists proving nothing | `test_tradeable_markets.py`, `test_universe_classes.py` |
| OT-24 | Point-in-time writer: one file a day, first write wins, every state present, never pruned | new |
| OT-25 | Enforce parity: eligible equals members that are normal and tradeable; the pair list equals it | `test_universe_parity.py` |
| OT-26 | Gate report: each gate's evidence; the bot never edits the mode | new |
| OT-27 | Digest names each newly inactive coin once, never twice | `api/tests/data/test_telegram_notifier.py` |
| OT-28 | Backlog members (no placement, or no pair identity) get cards after new graduates, within the cap, oldest first | `test_llm_onboarding_run.py` |
| OT-29 | Enrichment probe: at most 5 coins a run, watching first, class retries per day, universe rows include watching coins up to the band | new probe tests; refresh tests |
| OT-30 | Approved-files contract: schema ids, a corrupt file falls back to the last valid copy with one alert, committed files win, the override isolates tests | `test_llm_onboarding_overlay.py` |
| OT-31 | Class resolver order: owner lists, committed confirmations, the Telegram overlay, then automatic | `api/tests/data/attention/test_coin_class.py` |

**Hybrid** (owner PC, after deploy; the owner records the result in the phase report):

| Id | Scenario | Why not automated |
|---|---|---|
| OH-01 | `/status` on the real bot shows the new fields; the log file has the pass line; attention_discovery shows `current` or a reason that names a venue | needs the real Telegram chat, the real venues and the PC's data root |
| OH-02 | The first 08:00 delivery after slice A brings the re-proposed coins as cards | needs the real bot and real records |
| OH-03 | Slice B: one card, `[Approve All]`, the coin on /narrative and first bars on /collection within 5 minutes, with no file edit and no pull request | end-to-end on real hosts |
| OH-04 | The gate report lists the four gates and the coins that would leave Discovery under enforce | needs the real ledger |

**Agent-Probe** (an agent reads artefacts; no live provider call by an agent, D-32):

| Id | Scenario | Why an agent |
|---|---|---|
| OA-01 | A reviewer agent reads the golden card text, the `/status` text and the digest lines against D-2's banned list (verdicts, confidence badges, state labels on pages) | a wording judgement over many strings |
| OA-02 | A reviewer agent checks every new `llm_*` docstring and comment for the guarded word and for secrets | catches what a regex in review might miss before CI |

## N7. Risks

| Id | Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|---|
| OK-1 | Demoting Trends lets a wrong name through | low | a wrong Trends series for one coin | only confirmed names are applied; the ambiguous list still needs the owner's term; unconfirmed names are shown, not applied |
| OK-2 | Re-proposing every stuck record floods the chat | medium | noise | the daily cap (3) applies; oldest first; `/status` shows the queue |
| OK-3 | The pass now depends on the 07:40 refresh | medium | proposals later on a bad day | fallback time with `ledger_stale`; quiet hours end at 07:00, so 08:00 delivery is unchanged |
| OK-4 | Real Kraken pacing lengthens the job | certain | about 3 minutes at N = 150 [MATH: 150 x 1.2 s = 180 s] | inside the job's one-hour freshness window |
| OK-5 | The IPv4 pin fails on an IPv6-only network | very low | the job reads `unavailable` with a named reason | the reason names the transport error |
| OK-6 | The 12-day minimum admits a coin that soon falls out | medium | churn | exit hysteresis; history kept |
| OK-7 | An overlay merge bug changes a committed identity row | low | wrong bars on /pair-trading | committed rows win by construction; precedence tests; the committed-registry test stays untouched |
| OK-8 | `[Approve All]` half-applies | low | inconsistent pages | the all-or-nothing apply with restore; failure injected per file in tests |
| OK-9 | A pair market is approved on a bad price | low | wrong pair data | REF 5 rules; the price difference shown; narrative-only button |
| OK-10 | The enforce flip removes coins that shadow mode showed | certain on the day | /narrative and /pair-trading lose coins | the gate report lists them first (OH-04); the owner flips |
| OK-11 | Stopping inactive coins' collection removes data the owner wanted | medium | gaps if a coin returns | QB-2; stored bars kept within retention; collection resumes on return |
| OK-12 | The User-Agent-only Wikimedia tier is lower than our hourly volume | low | 429s | hourly cap setting; Retry-After; about 150 pageview calls a day is far below 500 an hour |
| OK-13 | New text in `llm_*` modules trips the git-word guard | medium | CI failure | constraint in both SPECs; OA-02 |
| OK-14 | Log rotation on Windows fails while another process holds the file | low | lost lines | only the bot writes its Python file; the launcher writes a different file |
| OK-15 | The unified card exceeds Telegram's limits | medium | send failures | golden card test with long evidence; quotes trimmed with a marker |

## N8. Owner probes (read-only, on the PC)

| Id | Probe | When | What it settles |
|---|---|---|---|
| OP-1 | Open the bot's new Python log and the last-pass file; compare with `/status` | after slice A | AC-A1 to AC-A3 on real data |
| OP-2 | Look in `~/trends_campaign.json` for any `metrics.verdict` equal to `use-term` or `use-topic` | any time, now useful | confirms RC-1 on real data (expected: none) |
| OP-3 | Read the venue status file: which venue fails, with which reasons | after slice A | confirms RC-2; settles Coinbase 400 versus 404 (C-1.3f) |
| OP-4 | Count coin records in held or needs_naming in the bot's state folder | now | the size of the AC-A7 migration |
| OP-5 | One `[Approve All]` end to end (OH-03) | after slice B | AC-B17 |

## Open Questions

Owner: j, for every question. Each has a recommended option; "take the recommendations" is enough.

- **QA-1 DefiLlama bulk snapshots: slice A or slice C?** (A, recommended) Slice C, as new metrics next to the per-coin series; slice A fixes the per-coin path's pacing, transport and failure handling. A bulk snapshot has no history, so switching the existing series would break its "never switch halfway" rule (N1.5). (B) Slice A as the directive says, with a new versioned series that starts on the switch day.
- **QB-1 Exit band for established members?** (A, recommended) 120 for every member, as today: 7 consecutive days outside 120 is already a strong signal, and there is no churn data yet; revisit when the point-in-time record shows churn. (B) 130 for coins that have been members for at least 90 days.
- **QB-2 Pair collection for inactive coins?** (A, recommended) New collection stops 24 hours after a coin turns inactive, for every universe coin, references excluded; stored bars are kept within the retention (daily bars for good); collection resumes when the coin returns. (B) Stop only for coins added through the Telegram overlay; committed registry coins are always collected.
- **QB-3 How is a pair market verified?** (A, recommended) The reviewed REF 5 rules (venue listing plus CoinGecko's ticker mapping for spot, venue fields for perps, price consistency for Hyperliquid); the difference to CoinGecko's USD price is shown on the card as information. (B) Add the directive's 1.5% CoinGecko price check as an extra condition (a new rule for the pair-trading contract).
- **QB-4 `hyperliquid-perp` bars?** (A, recommended) Stay pending: no bar fetcher exists, so approving the source would show nothing; Hyperliquid stays a tradeability venue and a verification venue. (B) Approve it and build the fetcher as a separate pair-trading slice first.
- **QB-5 Who flips shadow to enforce?** (A, recommended) The owner, once, by editing `coin_onboarding.json` after the bot reports all four gates passed and lists the coins that would leave (one-time setup under the mandate). (B) A Telegram command that writes the mode into a PC-local setting (a new write path for a setting that changes what both pages show).
- **QB-6 Cards for coins that are already members but were never onboarded?** (A, recommended) Yes: coins with no placement or no pair identity get cards too, sharing the daily cap after new graduates, oldest first. (B) Only coins that graduate from now on.

Program-level questions stay in the program SPEC (Q1 to Q15, Q3b, Q3c); v2.1 updates Q9 and Q13 and adds notes to Q6, Q7, Q8, Q10, Q12 and Q14 (N5).

## N9. Web sources (read 08-12-26)

| Id | Source | URL |
|---|---|---|
| OW-1 | Wikitech-l reply on the new API rate limits, 02-03-26 | https://www.mail-archive.com/wikitech-l@lists.wikimedia.org/msg97211.html |
| OW-2 | Wikimedia APIs, Rate limits (stored copy of the mediawiki.org page; the original returned not found to the fetcher) | https://backiee.wasmer.app/https_www_mediawiki_org/wiki/Special:MyLanguage/Wikimedia_APIs/Rate_limits |
| OW-3 | Wikimedia Analytics API access policy | https://doc.wikimedia.org/generated-data-platform/aqs/analytics-api/documentation/access-policy.html |
| OW-4 | Kraken support, API rate limits | https://support.kraken.com/articles/206548367 |
| OW-5 | Kraken, historical data guide | https://docs.kraken.com/exchange/guides/general/historical-data |
| OW-6 | Coinbase Exchange, get product candles | https://docs.cdp.coinbase.com/api-reference/exchange-api/rest-api/products/get-product-candles |
| OW-7 | "pytrends Is Dead" (secondary) | https://dev.to/esteban_ortega/pytrends-is-dead-heres-how-to-get-google-trends-data-in-2026-1a18 |
| OW-8 | Kraken, REST rate limits | https://docs.kraken.com/exchange/guides/rest/ratelimits.md |

## Phase-End Recommendation (RESEARCH)

- **Status**: complete for slices A and B; slice C is a delta on the program RESEARCH and SPEC (N5).
- **Next**: SPEC-A (RT2) can go to INNOVATE as soon as QA-1 is answered; it fixes the two decisive causes of today's silence (RC-1 Trends, RC-3 timing) and the venue warning (RC-2). SPEC-B (RT3) follows after SPEC-A is merged, because its card and overlays build on SPEC-A's pass record and the Trends change.
- **Strategy** (vc-agent-strategy-compare signals): slice A scores 4 of 7 (S1 api and deploy, S3 several approaches for pass timing and fact memory, S6 secrets in logs, S7 more than five files): a sequential pipeline with one INNOVATE agent is enough. Slice B scores 6 of 7 (adds S2 public API surfaces on two pages and S4 a two-system change across Narrative and Pair Trading): a workflow with a barrier between the overlay contract and the card. Details in each SPEC's gate.
