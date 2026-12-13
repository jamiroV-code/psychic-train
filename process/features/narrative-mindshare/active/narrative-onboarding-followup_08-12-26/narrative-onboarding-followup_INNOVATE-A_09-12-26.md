# Narrative onboarding follow-up, slice A: INNOVATE (Decision Summary)

- Feature: narrative-mindshare. Task folder: `process/features/narrative-mindshare/active/narrative-onboarding-followup_08-12-26/` (slice A).
- Phase: INNOVATE (RIPER-5). Date: 09-12-26. Baseline: main 8b406b9 (read-only worktree). Strategy: sequential (owner-approved).
- Inputs: SPEC-A v1.1 (READY, locked), RESEARCH 08-12-26, the code at 8b406b9. SPEC-B and the program SPEC skimmed for slice B impact only.
- Tool limits: I had Read only (Grep and Bash were not available), so I read files by path. Every `path:line` below was read at 8b406b9. Anything I could not read is in "Checks for the orchestrator".
- Orchestrator review (09-12-26): the last section. It answers checks C1 to C11, adds one finding (R-1) and gives the verdict.
- Skills applied (each read as procedure, not invoked as a tool):
  - vc-intent-clarify: restated the implementation question (Tier 0 below).
  - vc-context-discovery and vc-plan-discovery: routed through the SPEC and RESEARCH only. I did not scan `process/context/`; the orchestrator supplied the context.
  - vc-review-situation: baseline 8b406b9, detached worktree, no live checkout touched.
  - vc-scout: pattern table below.
  - vc-docs-seeker: no web access, so library claims are confirmed from repo precedent or marked unverified.
  - vc-feasibility-test: no approach rests on an unverified mechanism, so no probe line is needed (see checks).
  - vc-sequential-thinking: used on DP-1, DP-2, DP-6 and DP-10, where three or more dimensions compete.
  - vc-scenario: venues, Wikimedia and Telegram commands (section "Scenario and security notes").
  - vc-security: STRIDE on log redaction, the state-changing commands and PC-local files.
  - vc-predict: simple mode, five personas, run on the leading candidate.
  - vc-problem-solving: not needed, since several viable approaches exist.
  - vc-agent-strategy-compare: scored below.

## TL;DR

- Recommended overall candidate: **a keyed pass record with a three-link guard, a ledger-gated pass clock, one shared in-process Wikimedia gate, and a sequential, paced, IPv4 venue job that reports through a side channel.** It keeps every SPEC constraint. It adds no process dependency between the supervisor and the bot beyond the file reads they already do.
- OD-A10 is honoured and made stricter. The `ast` guard walks every stage function. Each `continue` and each early `return` must be directly preceded by a keying call whose key is in a registry. Two more links close the gaps an AST cannot see: a registry-to-call-site cross-check, and a runtime "no candidate disappears" test.
- The SPEC's two shared-rule worries (DP-8) are smaller than they look. V7 and the resolver already share one pure function, `wiki_verdict` (`llm_onboarding_validate.py:19,225`). The bug is that V7 passes the title where the coin's name belongs.
- Biggest finding the SPEC does not state: approving a coin whose Trends name is unconfirmed currently fails the apply (`llm_onboarding_run.py:533-535`, "no usable Google Trends keyword"). AC-A5 says the opposite. PLAN must relax that precondition (SPEC Gap SG-1).
- A second finding: the pass moves to 07:50, when the owner is awake. `run_daily` blocks the single-threaded bot loop, so `/status` and button presses wait for the whole pass (DP-6).
- PLAN strategy: honest score is 3 of 7 (S3, S6, S7). The threshold table says "parallel subagents". I still recommend **sequential**, because the Fit rule asks for 5+ independent items and there are only two halves. No rule forces a change.

## Session start (Tier 0)

- **I-S0 restatement.** The SPEC is locked, so INNOVATE explores *how* to meet AC-A1 to AC-A17. The questions are:
  - how stages report outcomes, and how the OD-A10 guard makes silent skips impossible;
  - how the pass is timed, and how Trends, Wikipedia, the venue job and the operator commands are built;
  - all of this with no new secret, no new host and no change to the launcher line or the all-or-nothing apply.
- **I-S1 and I-S2 (context and plans loaded).**
  - SPEC-A and the RESEARCH, in full.
  - The code under `api/data/attention/` (run, bot, validate, store, telegram, settings, resolver, sources, wikipedia, http_retry, spot_volume, defillama, trends_select, coin_ledger, onboarding_store), `supervisor_adapters.py`, `freshness_supervisor.py`, `logging_config.py`, `cache.py`, `telegram_notifier.py`, `deploy/start-narrative-bot.ps1`, `deploy/_common.ps1`, `llm_onboarding_fakes.py`, the guard suite.
  - Same-feature plans and SPEC-B: only to avoid blocking slice B.
- **I-S3 situation.** Detached worktree at 8b406b9. Baseline confirmed against the SPEC's note: `supervisor_adapters.py` gained only line 796, below every cited line. No active plan is continued. The only active work is this slice.
- **I-S4 strategy.** The owner approved sequential. I re-scored it at the end (section "Phase-End Recommendation Gate").

## Assumptions challenged

1. **"Two implementations of the Wikipedia rule need shared golden tests" (DP-8 framing).** In the code there is one rule already. `llm_onboarding_validate.py:19` imports `wiki_verdict` and `title_key` from the resolver, and `:225` calls it. The defect is the argument, `name=title` (`:225`), plus `onboarding_resolver.py:72-75`. The decision is therefore how to extend one function, not how to unify two.
2. **"A Trends check can be 'confirmed' for new coins" (AC-A6).** The campaign file only holds coins the owner has already tested (`trends_select.select` returns `untested` when `coin` is None, `trends_select.py:125-127`). A coin the bot has just found is almost never in it. After slice A, almost every new card will read "unconfirmed (optional)" and carry no Trends keyword. The "confirmed" path is real but rare. That shapes SG-1.
3. **"The 08:00 delivery is unchanged" (OD-A7, OK-3).** Quiet hours end at 07:00 (`llm_onboarding_run.py:149-156` reads `is_quiet_hours_brussels`). A pass at 07:50 is outside quiet hours, so its cards are sent at creation, not queued for 08:00. Only items created overnight or migrated with a `deliver_after` wait for 08:00. This is harmless but the SPEC timeline reads as if all cards go at 08:00.
4. **"Retry hourly forever is the supervisor's fault" (RC-2/C-1.3b).** The supervisor honours a job-set `next_attempt_utc` on a warning (`freshness_supervisor.py:1085-1087`). The job already has the hook. But `refresh_once` also re-fetches every not-listed coin on every retry, because a not-listed coin stores nothing, so `newest` stays `None` (`spot_volume_refresh.py:76-80`, `:89`). The back-off is a symptom. The missing fact memory is a cause.
5. **"The log must go where the other logs go" (DP-3).** Default `configure_service_logging` writes `<data_root>/logs/<service>.log` (`logging_config.py:86`). The launcher writes `%LOCALAPPDATA%\my_site\logs\narrative-bot.log` (`_common.ps1:9-11,14-55`). The default data root is `%LOCALAPPDATA%\my_site\data` (`cache.py:85-88`), so the two folders differ today. A collision needs the owner to set DataRoot to `%LOCALAPPDATA%\my_site`. The overlay's `log/` folder (`llm_onboarding_overlay.py:73-74`) is empty and bot-specific, so it is the safest target.
6. **"The pass is cheap, so `/status` blocking is not a concern."** At midnight nobody noticed. At 07:50 the owner will. `Bot.run` calls `tick()` and then `poll_once()` in one thread (`llm_onboarding_bot.py:210-219`), and the pass makes LLM calls with `min_seconds_between_calls` = 60 (`llm_onboarding.json:48`). See DP-6.

## Existing patterns (vc-scout)

| Pattern | Where | How an approach reuses it |
|---|---|---|
| `find_*` guard plus a negative test on a fake `api` tree under `tmp_path` | `test_freshness_coverage_guards.py:435-444`, `:521-527` | The OI-3 guard is a `find_unkeyed_branches(api_root)` function with an OT-02 negative test built the same way |
| Supervisor reads a file another process writes | `supervisor_adapters.py:698-725` (route feeder file), `:728-754` (bot heartbeat file) | The digest line reads the pass record file with a lazy import. No new process link |
| Job-set next attempt | `freshness_supervisor.py:45-63`, `:1085-1094` | Coin-level venue failures return a warning with `next_attempt_utc` set to the next daily slot |
| Next daily slot function | `spot_volume_refresh.py:96-101` | Reused unchanged, so `test_next_run_is_the_next_daily_slot_or_an_hour_after_a_failure` stays unchanged |
| IPv4 pin | `snapshot_chain_growth.py:110` (`httpx.HTTPTransport(local_address="0.0.0.0")`) | One shared client factory for the venue job and the legacy worker |
| Atomic JSON and bytes writers | `ov._write_bytes` (`llm_onboarding_bot.py:57`, `llm_onboarding_store.py:74`), `cache._atomic_write_json` (`onboarding_store.py:97`) | Pass record and venue status file use these. No raw `os.replace(` |
| `Pacer` with injectable clock, retry with Retry-After | `http_retry.py:41-86`, `wikipedia.py:26` | The Wikimedia gate wraps `Pacer`. `get_with_retry` gets an optional `retry_statuses` argument |
| Settings with exact key set and a committed JSON | `llm_onboarding_settings.py:29-33`, `llm_onboarding.json` | New settings keys go in the same change as the JSON |
| Redacting handler on a rotating file | `logging_config.py:18-41`, `:70-119` | Bot log reuses it |
| `redact` of keys and a text cleaner | `llm_client.py:54-64`, `http_retry.py:22-29` | LLM key redaction for the bot log. Reason redaction for venue samples |
| State files under `ov.state_dir()` | `llm_onboarding_bot.py:44-91` (heartbeat, offset, day) | Pass clock state extends `bot_day.json`. Pass record sits beside it |
| `last_advanced_date` in the coin ledger | `coin_ledger.py:95,107-110,150`, `onboarding_store.py:74` | The readiness test for the pass |
| Telegram `_fit` trimming | `llm_onboarding_telegram.py:50-60` | Model for priority trimming of `/status` to 4,096 characters |

## Approaches by decision point

### DP-1 Pass record and skip keys (AC-A1, FR-A1, PL-A2, PL-A3, B3, B6)

Facts. At 8b406b9 the stage functions contain 19 `continue` statements (definitions `:311,315,318,327,336`; keywords `:354,357,365,375`; eligible `:400,404,407,409`; coins `:419,423,442,447,462,469`) and about 14 early returns (run_daily `:199,202,217,221`; `return stop` at `:325,363,445`; eligible `:385,388`; deliver `:161,167,169,171,180`). Line 221 (`if client is None: return res`) is not in the 29-branch map in B3. Eligibility holds twelve of the branches in one loop (`:396-410`) and lists only the passing coins, so skipped coins vanish.

**Approach A: explicit keyed calls at every branch.** Each `continue` or early `return` is preceded by `res.skip(K.<KEY>, subject, detail)`. Keys are constants in a registry module.
- Pros: smallest diff; existing run tests keep their shape; easy to read.
- Cons: eligibility's twelve branches become twelve call sites; key order inside the compound test at `:399` must be fixed by hand.
- Dimensions: low complexity; touches `llm_onboarding_run.py` plus a new record module; low delivery risk.

**Approach B: each stage step returns an Outcome.** Per-candidate step functions (`_definition_step`, `_keyword_step`, `_coin_step`) return `Outcome(key, ...)` at every return, and loops carry no `continue`.
- Pros: strongest typing. The guard becomes "no `continue`; every `return` is an Outcome with a registered key".
- Cons: biggest diff; rewrites the loops that the existing tests exercise; higher regression risk for no gain over A plus a good guard.
- Dimensions: highest complexity.

**Approach C: table-driven eligibility plus explicit keyed calls elsewhere plus central error conversion.**
- Eligibility becomes an ordered rule table `(key, predicate)`. A single loop gives every ledger coin exactly one verdict, including coins beyond the daily cap. This is the only place where all candidates are enumerated.
- The effectful stages keep their loops with keyed calls (as in A).
- Exceptions are converted once, at `run_daily`: one `try/except` records `run:error:<Class>` (class name only), and the record is written in a `finally` path. Later stages do not run after an exception, exactly as today.
- Pros: OT-01 for eligibility becomes a table test; skipped coins are no longer invisible; small diff in the stages that matter for tests; `eligible()` can stay as a thin wrapper returning the old tuple list so existing tests do not change.
- Cons: the rule order becomes visible policy. A coin that is both watching and placed gets `not_member` first. Record this order in PLAN.
- Record shape: one atomic file `state/last_daily_pass.json` holding `{last: {full record with entries}, history: [30 x {day, outcome, counts, skip_counts}]}`. Counts and `skip_counts` are *derived* from entries at close, never incremented by hand, so they cannot drift. A single file means one atomic write and one reader for `/status` and the digest.
- Note: when a model stage returns a stop (`return stop` at `:325,363,445`), later stages are not reached. Record `stops` (B6) and let the conservation test exempt stages after a stop.

**Recommended candidate: C.** Reason: it puts the most branches behind a table and the least code under test change, and the guard in DP-2 covers the rest.

Second-order effects:
- Registry keys become a public vocabulary used by `/status`, the digest and slice B's card. Name them once.
- B3 lacks a key for `client is None` (`:220-221`). The guard will force PLAN to add `run:no_client` or remove the branch.
- A pass record with ~120 entries is about 10 KB. Only the last pass keeps entries. History keeps counts only.
- For slice B: the record schema should carry a `schema` field and tolerate unknown keys, so B can add fields without breaking readers.

### DP-2 The OI-3 branch-map guard (OD-A10: may not be dropped or weakened)

The guard is mandatory in every candidate. The question is what exactly it checks.

**Scope.** All functions in `llm_onboarding_run.py` named in a `PASS_STAGES` set (`run_daily`, `sweep`, `definitions`, `keywords`, `eligibility`, `coins`, `deliver`, and any step helper), plus a completeness rule: any function with a `PassResult` or `res` parameter that is not in `PASS_STAGES` or a small named non-stage set fails the build. A new stage cannot be added unnoticed.

**Keyed branch, precisely.**
- Every `ast.Continue` must be the statement directly after a keying call in the same block.
- Every `ast.Return` that is not the last statement of the function body must be directly preceded by a keying call, or return a keying call.
- A keying call is `Expr(Call(Attribute(<name>, skip|stop|note_key), args[0]=Attribute(K, <NAME>)))` where `K.<NAME>` exists in the registry. Block walking covers `If`, `For`, `While`, `Try` (body, handlers, orelse, finalbody), `With` and `Match`. Nested `def` or `lambda` inside a stage function is itself a violation.
- No escape hatch. If a legitimate non-skip `continue` ever appears, it should still be keyed.

**False-positive control.**
- Helpers outside `PASS_STAGES` are not scanned, so a loop `continue` in a pure helper is fine.
- The function's final `return` is exempt.
- Test-side fakes are out of scope.

**Pair it with two runtime checks.**
- *Reachability (OT-01).* A scenario table with one row per registry key. The test fails if a key has no row. Another test fails if a key has no call site (dead key). Each row forces its branch once and asserts that the record holds exactly that key for that subject.
- *Conservation.* For a pass that reaches a stage, every candidate the stage enumerates appears exactly once in the record. This closes what an AST cannot see: comprehension filters, `filter()` calls and silent drops inside helpers.

**OT-02 proof.**
1. Write a fixture module source under `tmp_path` with a silent `continue`, a silent early `return`, an unknown key `K.NOPE` and an unregistered `res`-taking function. Assert each is reported by line.
2. Run the guard on the real module and assert zero violations.
3. Add a mutation test: read the real module source, delete one keying line in memory, run the guard on the mutated text, and assert it fails. This shows the guard is not vacuous on real code.

Alternatives. (i) AST-only, no runtime links: cheap, but comprehension filters and helper drops stay possible. (ii) Decorator-based stage declaration: more machinery for no gain over the name set.

**Recommended candidate: AST adjacency guard plus registry cross-check plus conservation test plus mutation test.** It is strict, has no allowlist, and the first run on today's code would flag line 221, which shows it works.

Second-order effects: the guard file lives next to the existing `find_*` guards. Slice B will add stages for the card flow and must register them. The registry and `PASS_STAGES` are the contract PLAN for slice B inherits.

### DP-3 The bot's own log file (AC-A2, FR-A3, PL-A1, OK-14)

**Option 1: `configure_service_logging("narrative-bot", log_dir=ov.log_dir())`.** Folder `<data root>/llm_onboarding/log`. A different folder from the launcher's file, so no shared lock.
**Option 2: default folder `<data root>/logs/`.** One place for all service logs, but the same file name as the launcher's when a custom DataRoot equals `%LOCALAPPDATA%\my_site`.
**Option 3: a second handler written by hand.** Rejected: re-implements the redacting rotation the repo already has.

LLM key redaction.
- (a) Change the shared filter in `logging_config.py` to call `llm_client.redact`. This makes a generic logging module depend on an attention module, and changes every service.
- (b) Attach a small bot-local filter to the bot's handler after `configure_service_logging` returns. The shared helper's filter runs first and turns `exc_info` into `exc_text` (`logging_config.py:29-37`), so the bot filter must redact `msg` and `exc_text`. No shared-code change.

Windows rotation with one writer. This is the same `RotatingFileHandler` the API already runs on the same PC (`logging_config.py:107-113`), so the risk is the API's existing one. A reader that holds the file open without share-delete can make a rollover fail. The handler then keeps writing to the large file (a lost-lines risk, not a crash). This is a check, not a blocker.

Keep the launcher unchanged: nothing here touches `deploy/start-narrative-bot.ps1:37,56` or the pin in `test_llm_deploy_shape.py`.

Attach the file handler after the lock is won in `Bot.start()` (`llm_onboarding_bot.py:129-140`), not in `main()` (`:285`). A second bot instance that loses the lock then never opens the file, which avoids two writers.

**Recommended candidate: Option 1 with the bot-local LLM key filter (b), attached after the lock.** Keep `basicConfig` only as a stderr fallback before the handler exists.

Second-order effects: tests must call the helper with an explicit tmp `log_dir`, since pytest otherwise attaches nothing (`logging_config.py:83-84`). OT-03 should inject a fake key in a message and in a traceback.

### DP-4 Trends confirmation (AC-A5, AC-A6, FR-A6, FR-A7, PL-A4, RC-1, RC-8)

**Option 1: call the selector.** A pure function takes the coin's stored campaign record and calls `trends_select.select(symbol, coin, {kind: value}, ambiguous)`. Passing the proposed value as the "current keyword" makes the selector's own rule decide: the value wins when it is a usable candidate (`trends_select.py:155-158`, `:162-163`). Confirmed means verdict is `use-term` or `use-topic` *and* the selected term equals the proposed value (casefold). A listed ambiguous coin returns `needs-approval` (`:174-175`) and so stays unconfirmed, which matches D-30.
- Pros: same rule as the tooling by construction; outcome suffixes handled (`outcome.startswith("ok")`, `:74-75`); no private import.
- Cons: the reader of `~/trends_campaign.json` stays in the bot (I/O), so the pure function needs the file's `coins[symbol]` passed in.
**Option 2: re-implement a small rule in the validator.** Pros: no dependency. Cons: exactly the drift that caused RC-1 (`llm_onboarding_validate.py:31` vs the stored vocabulary). Shared golden tests reduce but do not remove it.
**Option 3: the tooling writes a derived decisions file.** Needs changes to owner-run tooling (not in scope) and goes stale until the owner reruns it.

Overlay-approved names count as decided. Use the merged keyword map's entries (owner plus approved plus overlay, `Runner.coin_context` at `llm_onboarding_run.py:124-125`) rather than only `owner_trends` (`:133`), with a different dropped-part text for "approved earlier".

Missing or unreadable campaign file: every Trends part reads "unconfirmed (optional)" with reason "campaign file not found". Nothing is held (B7).

Also required (not optional): `Runner.coin_changes` (`:506-514`) must apply a Trends name only when the proposal marks it confirmed; `_finalize` (`llm_onboarding_telegram.py:451-457`) must stop moving a pick to `held`; `recheck_held` (`:253-274`) goes away. See SG-1.

**Recommended candidate: Option 1.**

Second-order effects: new coins will usually show "unconfirmed (optional)". The Trends keyword for a new coin then comes from the owner's campaign tooling later, as today for any coin. `trends_hold_days` (`llm_onboarding_settings.py:31,73`) becomes dead. Keep the key (the exact-key-set validator would reject a removal, `:143-147`) and mark it unused.

### DP-5 Migration of held and needs-naming records (AC-A7, FR-A8, PL-A5)

**Option A: one-time, marker-driven.** A marker file records that the migration ran; the first pass migrates everything.
**Option B: idempotent step on every pass.** At pass start, any record in `held` or `needs_naming` moves to `proposed`, until none remain.
**Option C: schema upgrade on load.** Rejected: `st.load` is a read path; writing from it hides a state change, and `all_records()` is called inside loops.

Enforcing "no record can enter those states again". Remove the entries that lead into `held` and `needs_naming` from `TRANSITIONS` (`llm_onboarding_store.py:21-27`: `proposed→held`, `picking→held`, `held→needs_naming`). Keep the names in `STATES` and `BLOCKING` (`:19-31`) so old records stay readable and still block their coin until migrated. Add `held→proposed` (kept) and `needs_naming→proposed` (new; `needs_naming` is terminal today, `:28`). An OT-07 assertion checks that no value set in `TRANSITIONS` contains either name.

The cap. The SPEC says "moved to proposed once, by the first pass" and "at most 3 a day, oldest first". These two sentences conflict if records are delivered as soon as they are `proposed`, because `sweep` delivers every `proposed` record at once (`llm_onboarding_run.py:235`) and the daily cap of 3 is applied only at creation (`:393-394`). Cheapest reading that satisfies both: migrate all at once, but give each migrated record a `deliver_after` by cohort (oldest three get today's 08:00, the next three tomorrow's, and so on). `deliver()` already honours `deliver_after` (`:162-169`). No new delivery logic. Each migrated record gets a history entry with actor "system" and reason "Trends no longer holds", and its stored `trends_state` is rewritten to "unconfirmed" so the card marks the part "unconfirmed (optional)".

**Recommended candidate: Option B with the cohort `deliver_after`.** It is crash-safe (no marker to lose), restart-safe, and covers a missed record. Cost: one scan of the records the sweep already reads.

Second-order effects: the migrated cards are in addition to up to 3 new-coin proposals a day, so the owner may see up to 6 cards a day for a few days. Put this to the owner (question Q1). Old held records carry 07-12 evidence; V13 re-check at approval (`recheck_for_apply`, `llm_onboarding_validate.py:265-279`) still applies. `/requeue` accepts `held` and `needs_naming` (DP-14) so an owner can clear them early.

### DP-6 Pass timing (AC-A14, FR-A15, PL-A6, RC-3, OI-7)

Facts. Today `tick()` runs the pass whenever `bot_day.json` differs from today and records the day only after the pass returns (`llm_onboarding_bot.py:146-156`). An exception is swallowed by the loop's `try/except` (`:214-217`), so the day is never recorded and the pass repeats every round. The ledger's day is `last_advanced_date`, set from the snapshot date (`coin_ledger.py:107,150`).

**Option A: poll the ledger from the bot loop.** From 07:50 Brussels, each tick checks `read_ledger()["last_advanced_date"] == today`. The pass runs when true. At 09:00 it runs anyway with `run:ledger_stale`.
**Option B: a ready marker written by the 07:40 refresh.** Cross-process contract; changes `scripts/refresh_attention.py` (not in slice A's file list, and slice B changes the same script). If the refresh crashes there is no marker, so the fallback runs anyway.
**Option C: fixed time only.** Simplest, but a refresh that finishes at 07:55 would make a 07:50 pass stale every day.
**Option D: watch the ledger file's mtime.** A cheaper form of A.

State and restart. Extend `bot_day.json` (old files hold only `day`, so keep reading them) with `{day, attempts, state, retry_not_before}`. Write `attempts+1` and `state: "started"` *before* the pass. A crash or restart mid-pass then leaves an unfinished attempt, treated as an error with a retry 60 minutes later. Rules: run if no attempt today; or if the last outcome was an error, attempts is 1, and now is at or after `retry_not_before`. Never otherwise. The retry time is an absolute UTC `timedelta`, not local-clock arithmetic; a retry that would cross Brussels midnight is dropped because the next day's pass supersedes it.

DST. The 07:50 to 09:00 window never overlaps the 02:00 and 03:00 changes. The day key is the Brussels local date. Both changes are covered by OT-14 with the OI-7 clock fixture, crossing midnight and each change.

Isolate the decision in one pure function `due(now, day_state, ledger_day, settings) -> run | wait | done (stale?)`, so OT-14 is a table test.

Also required by the redesign. `tick()` currently runs the sweep only in the `elif` branch (`:157-160`). Once the pass no longer runs at midnight, the sweep (expiry, queued 08:00 deliveries, interrupted approvals) must run on its own cadence regardless of whether the pass is due, or an 08:00 queued card waits for a ledger that arrives at 09:00.

**Recommended candidate: Option A, with Option D's stat precheck to avoid parsing the ledger every 25 s.**

Second-order effects.
- The loop is single-threaded (`:210-219`): while `run_daily` runs, no Telegram update is read. With 60 s between model calls and up to a few calls per coin, `/status` and button presses can wait several minutes at about 07:50 to 08:10. `min_seconds_between_calls` behaviour in `llm_client` was not read (check C7). Options for the owner: accept; or later poll between items (not slice A).
- A ledger that lands after the 09:00 stale pass gets no second pass (AC-A14 forbids it). The coins wait for the next day (SG-5).
- Cards from a 07:50 pass are sent at creation, not at 08:00 (assumption 3).

### DP-7 `/status` and the digest line (AC-A3, AC-A4, FR-A4, FR-A5, PL-A10)

Who reads what.
- The bot's `/status` reads: the pass record (same folder, same process); the stores (`st.all_records()`); the ledger (`onboarding_store.read_ledger()`, for member, watching and inactive counts); the venue status file written by the API; the LLM budget (`runner.d.client.budget.summary()`, already used at `llm_onboarding_telegram.py:475`).
- The launcher gives the bot the same data and cache roots as the API (`start-narrative-bot.ps1:17-35`), so the venue file path resolves in both. A stale file (older than about 36 hours) reads "stale", and a missing one reads "unavailable" (invariant #1).
- The supervisor's digest reads the pass record by a lazy import inside `build_digest_message` (`telegram_notifier.py:631`). The module already imports in the other direction (`llm_onboarding_run.py:25` imports `BRUSSELS_TZ`), so a module-level import would be circular. This is the same file-read pattern as `supervisor_adapters.py:728-754`.

Shape. Build `/status` from a plain-data input struct with a pure renderer that trims by section priority to 4,096 characters (the notifier already exports the limit, imported at `llm_onboarding_telegram.py:19`), listing at most N coins per section plus "+k more". Counts, states and reasons only, no health verdict words (D-2). A regex over the rendered text, in the spirit of `BANNED_COPY_RE` (`test_freshness_coverage_guards.py:232`), makes the D-2 wording check automatic and complements OA-01.

Alternatives. (1) One message with priority trimming (SPEC wording, recommended). (2) Several messages: violates "one message". (3) A compact message plus sub-commands such as `/status venues`: extra commands the SPEC does not ask for.

Digest line. The "stuck" set needs a definition (SG-4). Recommended: coins whose last pass key is `coin:blocking_failed`, `coin:blocking_held` or `coin:blocking_needs_naming`, plus `coin:detail_unavailable` and `coin:send_failed`. Rejected-by-owner and awaiting-decision coins are not stuck. Reason shown is the most frequent key.

**Recommended candidate: file-mediated reads, pure renderer with priority trimming, lazy-import reader for the digest.**

Second-order effects: `/status` for the venue part depends on slice A's status file (DP-11). The record reader must never raise. A corrupt pass record reads "pass record unreadable", not blank.

### DP-8 Wikipedia name and redirect rules (AC-A8, FR-A9, RC-6, W-1 to W-7)

Facts. `wiki_verdict(symbol, name, page, ...)` uses `name` both as the candidate title and as the text to find (`onboarding_resolver.py:58-83`). A canonical title different from the candidate returns `pending: redirect` (`:72-73`). V7 calls it with the model's title as `name` (`llm_onboarding_validate.py:225`). The page reader returns `(page, state)` (`onboarding_sources.py:130-150`), but the bot drops the state: `fetch_wiki` returns only `[0]` (`llm_onboarding_bot.py:268-270`), so a 404 and an outage both reach `wiki_verdict` as `None` and read "no article for the name" (`:63-64`).

**Option 1: one function, with the roles split.** Add `candidate` (the title fetched) separate from `name` (the coin's name used for the first-sentence test), strip a trailing parenthetical when matching, drop the redirect refusal while keeping every later check (`:74-80`), and take a small `WikiPage` result with a state. `Deps.fetch_wiki` and `CoinContext.wiki_page` return it. The resolver calls the same function with `candidate = name`.
**Option 2: two implementations plus shared golden tests.** Duplicate logic for no benefit, since they share a function now.
**Option 3: rewrite as a table of rules.** Over-built for seven golden cases.

"Pending" must never wait. In V7 a refusal only drops the part (kept). In the resolver, `pending` currently means "waits for the owner" (`test_wikipedia_refusals_wait_for_the_owner`). The new rule maps every refusal to an explicit `none` with its reason, and the caller of the resolver (outside the files I read) must stop queuing it (check C2, SG-3). "Title already held by another coin" is read from `taken`, built from the merged owner plus approved plus overlay titles (`llm_onboarding_validate.py:224`; `onboarding_resolver.py:103-118`), which both callers use. "No article" is a 404; "unavailable" is a 429, 5xx, timeout or a 200 without `type` and `titles`.

Golden cases W-1 to W-7 stay as written, as one table of recorded page shapes, run through both entry points (OT-08).

**Recommended candidate: Option 1.**

Second-order effects: the existing test `test_wikipedia_refusals_wait_for_the_owner` is rewritten, not deleted. The `State` vocabulary already has `no-article` and `unavailable` (`types.py:8`), so no new state words.

### DP-9 Wikimedia pacing (AC-A9, FR-A10, PL-A11, OK-12)

Who calls Wikimedia (from the RESEARCH, C-1.2c): the 07:40 attention process (pageviews for about 150 coins, plus the resolver's page summaries), and the bot process (page summaries for at most a few coins a day; V7 passes `pageview_days=0`, so the bot makes no pageview calls). They are separate Python processes. Today the pageview `PACER` is a module global at 0.25 s (`wikipedia.py:22,26`) and page summaries are not paced at all (`onboarding_sources.py:130-150`). The full list of call sites was not grep-able here (check C1).

**Option A: one in-process gate, shared by both modules.** A small neutral module holds one `Pacer(0.5)`, a sliding one-hour window counter across both endpoints, and a "cool-off" after a final 429 or 503 so remaining calls fail fast as `capped` instead of hammering. `wikipedia.py` and `onboarding_sources.py` both go through it. `get_with_retry` gets an optional `retry_statuses=(429, 503)` argument so other fetchers keep today's behaviour (`http_retry.py:70-86` retries 429 only). Retry-After seconds are honoured with a cap; an HTTP-date value is not parsed (`retry_delay` handles floats only, `:57-67`) and falls back to the exponential delay (check C9).
**Option B: add a cross-process limiter** (a lock file or a shared "next allowed" timestamp). Doubles the Windows file-locking surface for about 160 calls a day.
**Option C: only raise `MIN_INTERVAL_SECONDS` to 0.5.** Leaves page summaries unpaced and gives no hourly cap or Retry-After handling for 503.

Volume. About 150 pageview calls plus a handful of summaries a day. Even with both processes bursting at 2 calls a second for a few minutes, the hourly count is far below 300 and the published 500-an-hour figure for unidentified clients [RESEARCH OW-2]. The hourly cap setting lives in `llm_onboarding.json`, which only the bot reads. The attention process uses the module default. That is an asymmetry to state in PLAN.

**Recommended candidate: Option A.** Test with an injectable clock and sleep (OT-09).

Second-order effects: the gate's state resets on process restart; the bot is long-lived so its count is meaningful, the attention process is one-shot. A 200 without `titles` or `type` returns `(None, "unavailable")` instead of "not an article" (`onboarding_sources.py:143-149`).

### DP-10 Venue job transport and pacing (AC-A11, FR-A12, RC-2, OK-4, OK-5)

Facts. The clamp is `time.sleep(min(float(pace), 0.25))` (`supervisor_adapters.py:540`). The declared paces are Binance 0.1, Coinbase 0.2, Kraken 1.2 (`spot_volume.py:26`) and DefiLlama 0.3 (`spot_volume_refresh.py:42`). The loop is venue-major (`:71-92`), and `sleep(pace)` runs after every fetch, never for skipped coins (`:77-81`).

IPv4. The repo already pins with `httpx.HTTPTransport(local_address="0.0.0.0")` (`snapshot_chain_growth.py:110`; RESEARCH C-1.3c lists the other two uses). Put it in one factory used by the supervisor job and by the legacy worker's default client factory (`spot_volume_refresh.py:112`). Test the factory by asserting the transport kwargs, not private attributes. One httpx fact to confirm: when a custom `transport=` is given, environment proxy settings are not used (check C3). The PC is not expected to use a proxy.

Pacing options.
- **A: remove the clamp and keep `sleep(pace)`, sequential.** Runtime on a cold run at 150 coins is about 15 s (Binance) plus 30 s (Coinbase) plus 180 s (Kraken) plus 45 s (DefiLlama), about 4.5 minutes, well inside the supervisor's one-hour freshness window [RESEARCH OK-4]. Steady state is far shorter, because coins with yesterday's data are skipped. Tests record sleeps and assert each is at least the venue's declared pace.
- **B: a `Pacer` per venue.** Sleeps only the remaining gap, so a 0.5 s response with a 1.2 s pace costs 1.2 s, not 1.7 s. Saves about a third of Kraken's time. More machinery; needs a fake clock plus a fake sleep.
- **C: venues in parallel threads.** Cold run drops to about 3 minutes. Adds threads, shared counters and harder deterministic tests for a gain nobody needs.

Venue-level early stop. On a rate-limited or blocked class (B4), stop that venue for the run and name it. After a bounded number of consecutive network errors (the number is a PLAN decision), treat the whole venue as down. Rate-limit "back-off within the run" needs a bound (check C4 for the unverified Kraken error string).

**Recommended candidate: A, with a floor constant per venue asserted in a test (Kraken at least 1.0) and the IPv4 factory.** B is a safe later optimisation.

Second-order effects: a 4.5-minute job holds one of the supervisor's four worker slots (`max_workers=4`, `freshness_supervisor.py:34`). The supervisor has a 15 s heartbeat in its own thread, so it stays live. `refresh_once` is shared with the legacy worker; its return shape (`dict[str, dict[str, int]]`) stays, and new detail goes through an optional side-channel report argument (DP-11).

### DP-11 Venue status file and the named reason (AC-A10, FR-A11, PL-A7)

Location. `cache.cache_root() / "attention" / "_status" / "spot_volume_last_run.json"`. `_reports` already exists as a sibling (`supervisor_adapters.py:700`); whether `_status` does is unconfirmed (check C5). Do not use `cache.CACHE_ROOT` directly in new data modules; the storage guard flags it (`test_freshness_coverage_guards.py:281-283`). Write with `cache._atomic_write_json` (`onboarding_store.py:97`).

Content: run timestamp and day; per venue `written, ok, skipped, fact, failed`, a `stopped` flag with its class, and up to five samples `{symbol, reason}` with reasons passed through `http_retry.redact` (120 chars max, URLs and IPs removed, `http_retry.py:12-29`).

Reason on /system: compose from the same data, for example "kraken: 3 failed; coinbase: stopped (rate limited)", kept short. Whether /system or the web layer maps reasons through a closed vocabulary was not checked (C6); precedent for a closed set exists for Pair Trading (`PAIR_TRADING_CLOSED_CODES`, `supervisor_adapters.py:758-780`).

Alternatives. Keep results only in memory (what `SupervisorSpotVolumeBridge` does, `spot_volume_refresh.py:198-217`): fails AC-A10. Or write one file per venue: more files, no gain.

**Recommended candidate: a single status file, written once at the end of the run.**

### DP-12 Fact memory and retry semantics (AC-A12, FR-A13, PL-A9)

**Option A: day-scoped file per venue** (`attention/_status/facts_<venue>.json`, `{day, facts: {SYM: class}}`, cleared at the UTC day change, written once at the end of each venue loop).
**Option B: in-memory dict.** Lost on API restart; survives the within-day retries that cause today's churn. `/status` cannot show it.
**Option C: rows in an existing store.** The parquet stores hold values by day (`store.py:20-90`); facts are not values. Rejected.

Retry semantics. After `refresh_once`, classify each venue:
- *Venue-wide failure*: it was stopped by a rate-limit or block class, or every attempted coin failed (with a minimum attempt count, PLAN decides). Return a warning (or unavailable) with no `next_attempt_utc`, so the supervisor keeps its 60 s doubling back-off (`freshness_supervisor.py:1088-1094`).
- *Coin-level only*: a warning that names the venue and count, with `next_attempt_utc = spot_volume_refresh.next_run_after(now, retry=False)`. The supervisor honours it (`:1085-1087`).
- *Clean*: `current`.

This reuses the legacy `next_run_after` untouched, so `test_next_run_is_the_next_daily_slot_or_an_hour_after_a_failure` stays unchanged. The legacy worker's own retry (`run_pass` returns `any(c["failed"])`, `:135-144`) is a separate path and keeps its hourly retry.

**Recommended candidate: Option A, per venue as the SPEC says.** Facts are keyed by class, not by reason text, replacing `_FACT_REASONS` string matching (`:38`).

Second-order effects: a coin-level warning stays visible for up to a day, and the morning digest names the venue daily until the coin recovers (the intent). The warning branch still increments `consecutive_failures` (`:1081`), once a day.

### DP-13 Answer classes and Kraken names (AC-A13, FR-A14, PL-A8, B4)

**Option A: a new `answer_class` field on `SourceSeries`** (`types.py:13-19`, a mutable dataclass; a trailing default is backward compatible). Explicit, but widens a shared type.
**Option B: one table-driven classifier** (`classify(venue, status, body) -> class`) with B4 as data, and a closed vocabulary of reason strings per class. Fetchers keep their signatures, so existing fetcher tests still pass. `refresh_once` decides the effect from the class table (store, fact, coin failure, venue stop).
**Option C: classify inline in each fetcher.** Today's style; B4's nine rows would spread over three functions and DefiLlama's own helper.

The classifier makes OT-13 a literal table test of B4. Kraken names: a venue-local map next to the fetcher (`BTC` to `XBT`, `DOGE` to `XDG`), leaving the tradeability alias table alone, as PL-A8 says. B4's Kraken "too many requests" string is marked [DIR] (unverified); treat it as a hypothesis (check C4).

**Recommended candidate: Option B.** Second-order effect: DefiLlama's fetcher raises on 5xx and returns empty on 4xx; the classifier must cover it, or the table has a hole.

### DP-14 `/requeue` closing (AC-A17, FR-A16, CX-8)

Current behaviour: `/requeue` writes a timestamp into `requeue.json`, and `eligible()` ignores older records (`llm_onboarding_telegram.py:486-498`; `llm_onboarding_run.py:401-402`).

**Approach: a closed `requeued` state.**
- Transitions into it from `failed`, `rejected`, `expired`, `held`, `needs_naming` and `sent` (the SPEC diagram). PLAN decides whether `proposed` and `picking` also qualify. Never from `approved`, `applied` or `recorded_shadow`.
- It is terminal and not in `BLOCKING` or `OPEN` (`llm_onboarding_store.py:28-32`).
- The history entry has actor "owner", reason "requeue" and the time. A `sent` record also gets its message edited so the stale keyboard goes (`edit_outcome`).
- Closing the records also fixes the sweep problem: nothing re-checks a closed record, and the "expired twice" count (`:408`) stops counting records that left `expired`.
- `/requeue` of a symbol with nothing to close answers "nothing to requeue". Keep `requeue.json` for definitions (`requeue def:<id>`).
- `/status` lists coins whose latest record is `requeued` as queued.

**Alternative:** keep the timestamp and also close the old record. Two mechanisms for one idea; rejected.

**Recommended candidate: the closed state.** Second-order effect: the existing `requeue.json` entries for coins keep working until they age out.

## Library and mechanism checks

Confirmed from the repo or the RESEARCH:
- IPv4 pin by `httpx.HTTPTransport(local_address="0.0.0.0")` is used in production code (`snapshot_chain_growth.py:110`); `api/pyproject.toml:16` requires `httpx>=0.27`.
- `DatasetRunResult.next_attempt_utc` is honoured for a warning (`freshness_supervisor.py:45-63`, `:1085-1087`).
- `configure_service_logging` is idempotent, redacting, rotating, writes nothing under pytest unless given a folder (`logging_config.py:70-119`).
- Wikimedia limits and pageviews guidance, Kraken's 1 s pacing: RESEARCH Library/API Findings and OW-2 to OW-5, OW-8.
- Ledger readiness: `last_advanced_date` is set from the snapshot date (`coin_ledger.py:107,150`) and validated (`onboarding_store.py:74`).

**Checks for the orchestrator** (exact questions; none changes the recommendation if the answer is the expected one):
- **C1.** Every call site of `wikipedia.fetch_series` and `onboarding_sources.fetch_wiki_page` (including `api/scripts/refresh_attention.py` and `supervisor_adapters.py`): which process, when, and whether any other supervisor job calls Wikimedia.
- **C2.** Where does the resolver's `pending` verdict go after `wiki_verdict` returns it (the caller in `refresh_attention.py` or `onboarding_store`), and what must change so nothing waits for a hand edit?
- **C3.** With the installed httpx version, does `httpx.Client(transport=HTTPTransport(local_address="0.0.0.0"))` ignore environment proxy settings, and does the connect succeed over IPv4 on a Windows host that prefers IPv6? The repo precedent says yes in practice (chain-growth job). Has that job been green on the PC since 07-12?
- **C4.** Kraken's rate-limit error strings: is `EGeneral:Too many requests` real (the SPEC marks it [DIR])? Settle `EAPI:Rate limit exceeded` and `EService: Throttled` against OW-8. Also Coinbase 400 (probe OP-3).
- **C5.** Does `<cache>/attention/_status/` exist and is anything else written there? (`_reports` exists, `supervisor_adapters.py:700`.)
- **C6.** Is the `attention_discovery` reason rendered through any closed vocabulary, length limit or banned-word filter on /system or the web layer?
- **C7.** Does `llm_client.complete` sleep to honour `min_seconds_between_calls` = 60 (`llm_onboarding.json:48`)? That sets how long `/status` is blocked at 07:50.
- **C8.** Is `snapshot["date"]` (the ledger day) the UTC date or the Brussels date? At 07:50 Brussels both are the same day, but the readiness test should compare like with like.
- **C9.** Does Wikimedia send Retry-After as seconds or as an HTTP date? `retry_delay` handles seconds only.
- **C10.** Does `os.replace` over a file that another process holds open for reading raise on Windows with the atomic helper used here? Precedent: the heartbeat file is written every loop and read every 15 s (`llm_onboarding_bot.py:213`; `supervisor_adapters.py:728-754`).
- **C11.** The `attention_discovery` dataset spec (freshness window, any job timeout) in `dataset_registry.py`, which I could not locate by reading.

VC-FEASIBILITY-PROBE-NEEDED: none. No candidate rests on a mechanism that the repo cannot confirm. C3 and C10 are questions with production precedent and are covered by OH-01 on the PC, so they do not gate the recommendation.

## Scenario and security notes

**vc-scenario, venues.**
- IPv6-only network: the IPv4 pin makes every venue fail with a transport error; the reason must name it (OK-5), and every coin failing makes the venue-wide branch trigger (back-off, not daily).
- Binance 451: venue-level, named, hourly back-off. Binance 429/418: stop the venue for the run.
- Coinbase 400 vs 404: 400 stays a named coin-level failure until OP-3.
- Kraken error arrays with HTTP 200: classification must read the body, not just the status (`spot_volume.py:89-95`).
- Partial JSON, empty arrays and all-NaN volumes: already `empty response`, a fact class; confirm it stays remembered, not retried.
- A clock change near 00:40 UTC: the fact file is keyed by UTC day.
- A venue that hangs: each call has a 20 s timeout (`spot_volume.py:27`); 150 coins would take 50 minutes. The consecutive-error early stop is what protects the hour.

**vc-scenario, Wikimedia.**
- 200 with no `type` or `titles`: unavailable, not "not an article".
- Titles with underscores or leading lowercase: `_norm_title` handles them (`onboarding_resolver.py:37-39`).
- A redirect loop or a redirect to a non-crypto page: refused by the unchanged later checks.
- 503 with an HTTP-date Retry-After: falls back to exponential delay (C9).
- After a final 429, the gate's cool-off means the rest of the pass sees `capped`, not hammering.

**vc-scenario, Telegram commands.**
- Repeated `/requeue SYM`: the second finds nothing to close and says so.
- `/requeue` during a pass: the loop is single-threaded, so commands wait, no race (but see DP-6 UX).
- `/pause` during a pass: takes effect at the next pass, as today.
- Unknown symbol: closes nothing, no error.
- A redelivered update after restart: dropped by `is_stale` unless it is a button of an open proposal (`llm_onboarding_bot.py:94-105`).

**vc-security (STRIDE).**
- *Log redaction (Information disclosure).* The new file is PC-local under `<data root>/llm_onboarding/log`, user-private by Windows profile. Risks: the Cloudflare account id appears in provider URLs (`llm_onboarding.json:8`; covered by `ACCOUNT_ENV`, `llm_client.py:41,54-57`), and tracebacks. Mitigation: shared filter plus bot-local LLM filter over `msg` and `exc_text`; OT-03 covers both. Residual: a secret shorter than 4 characters is not redacted (`llm_client.py:57`); acceptable.
- *`/requeue`, `/pause`, `/resume` (Spoofing, Tampering, Elevation).* Served only for the allowlisted chat and user, forwarded messages dropped (`llm_onboarding_telegram.py:209-210,252-266`). `/requeue` takes a symbol matching `[A-Z0-9_]{1,24}` (`:491`). The new `requeued` transition is recorded in history with actor "owner" (Repudiation covered). Denial of service by repeated `/requeue` is bounded by the daily creation cap and the LLM budgets. No new privilege.
- *PC-local files the bot writes (Tampering, Information disclosure).* The pass record holds symbols, keys, counts and exception class names only (B6). No message text, evidence quotes, keys or chat ids. Atomic writes (`ov._write_bytes`); a corrupt file reads as explicit "unreadable", never raises. Local tampering requires PC access, which D-1 excludes.
- *Venue samples.* Reasons are redacted to 120 ASCII characters (`http_retry.py:22-29`) before they reach the file, `/status` or `/system`.
- No unmitigated STRIDE threat. Flag: the redaction and the allowlist are the two controls the plan must keep tested.

## Decision Summary

### Chosen Approach

**Keyed pass record with a strict three-link guard (DP-1 C, DP-2), idempotent migration with cohort delivery (DP-5 B), a ledger-gated pure pass clock (DP-6 A), one shared in-process Wikimedia gate (DP-9 A), and a sequential, paced, IPv4 venue job with table-driven answer classes, a side-channel report, a status file and per-venue fact memory (DP-10 A, DP-11, DP-12 A, DP-13 B).** Rationale: it meets every acceptance criterion with the least change to code that existing tests pin, and it turns OD-A10 into three independent mechanical checks.

The other decision points take these candidates:
- DP-3: the overlay `log/` folder with a bot-local LLM key filter, attached after the lock is won.
- DP-4: the selector with the proposed value as the current keyword.
- DP-7: file-mediated reads with a pure, priority-trimmed renderer.
- DP-8: one `wiki_verdict` with the name and candidate roles split.
- DP-14: a closed `requeued` state.

### Why This Over Alternatives

| Alternative | Why rejected |
|---|---|
| DP-1 B (Outcome-returning steps) | Biggest diff and test churn for little gain over A plus the guard |
| DP-1 A alone | Leaves twelve eligibility branches as hand-written call sites and keeps skipped coins invisible |
| DP-2 AST-only guard | Misses comprehension filters and helper drops; OD-A10 asks for impossible, not unlikely |
| DP-3 default `logs/` folder | Works, but shares a name with the launcher's file and mixes bot lines with API lines |
| DP-3 change the shared filter | Makes a generic module depend on the LLM client and changes every service |
| DP-4 re-implement the rule | Recreates the drift that caused RC-1 |
| DP-4 derived decisions file | Needs tooling changes outside the SPEC and goes stale |
| DP-5 marker-driven | A lost or stale marker leaves records stuck; the idempotent step is simpler |
| DP-5 upgrade on load | Hides a write inside a read path |
| DP-6 ready marker | New cross-process contract and a change to a file slice B also edits |
| DP-6 fixed time | A refresh that finishes late makes every pass stale |
| DP-7 several messages or sub-commands | Not what AC-A3 says |
| DP-8 two implementations | They already share one function; duplicating adds drift |
| DP-9 cross-process limiter | Heavy Windows locking for about 160 calls a day |
| DP-10 parallel venues | Threads and shared counters for no needed gain |
| DP-10 per-venue `Pacer` | Valid later optimisation; saves a third of Kraken's time at the cost of a fake clock in tests |
| DP-12 in-memory facts | Lost on restart and invisible to `/status` |
| DP-13 inline classes in each fetcher | B4's nine rows would spread across four functions |
| DP-14 timestamp plus closing | Two mechanisms for one idea |

### Risk Predictions

vc-predict, simple mode, on the overall candidate. Deep-mode triggers considered: patterns that failed before in this codebase (the 0.25 s clamp history `8236ab7`, the PR #269 stderr trap). Both are *avoided* by design (the clamp is removed; the launcher is untouched), so no deep research is requested. I record this as a caveat, not a trigger.

- **Architect.** The record, the registry and the pure clock give three small seams that slice B can extend. The coupling between the bot and the API stays file-based, as today. Concern: the registry vocabulary is now shared by four readers (guard, `/status`, digest, slice B card); changing a key later has a wide blast radius.
- **Security.** No new secret, host or privilege. The two controls to keep tested are redaction (`msg` and `exc_text`) and the owner allowlist on `/requeue`. Concern: the new `/status` text exposes more state in the chat; it stays in the owner's private chat and is redacted.
- **Performance.** Cold venue run about 4.5 minutes, inside the one-hour window; steady state seconds. Ledger polling is a stat precheck. Concern: a 4.5-minute job occupies one of four supervisor workers.
- **UX.** The owner gets answers in Telegram instead of on the PC, which is the mandate. Concerns: `/status` is unresponsive while the 07:50 pass runs; up to 6 cards a day for a few days during the backlog; new coins mostly arrive with an unconfirmed Trends part.
- **Devil's Advocate.** "The guard will annoy you." It has no allowlist, so a justified non-skip `continue` must still be keyed; that is the intended trade. "Three links is over-engineered." Each link catches a different failure (branch without key, key without branch, candidate that vanishes); the first run on today's code already finds line 221. "The venue job was fine, just slow." Not so: facts re-fetch every retry, and failures are anonymous.
- **Consensus.** Proceed. The three conditions: PLAN resolves SG-1 (apply with no Trends keyword), PLAN fixes the stuck-set definition, and the orchestrator answers C2 (the resolver's pending path) before PLAN freezes the file list.

### Key Constraints Accepted

- **OD-A10:** the branch-map guard stays, with no allowlist and no weakening. It runs on the real module and on a fixture (OT-02), plus a mutation check.
- **OD-A11:** W-1 to W-7, the B4 answer classes and every pre-merge command in B8 stay. New tests are added; none removed or weakened. Rewritten tests listed in B8 are rewritten, not deleted.
- **OD-A8:** only the per-coin DefiLlama path changes. No bulk snapshots.
- Launcher line `& $config.UvPath @botArgs` and the deploy-shape pin unchanged; no stderr redirect in PowerShell.
- No subprocess or guarded word in any `llm_*` module (new modules included); no raw `os.replace(` or `.to_parquet(`.
- `deny_network` in every `test_llm_*` module; no live provider call from any test; agents make none (D-32).
- The all-or-nothing apply and its file order stay. Committed owner files still win.
- Show data, not verdicts (D-2); explicit states, never 0 or blank (invariant #1); $0 (invariant #4).
- `test_next_run_is_the_next_daily_slot_or_an_hour_after_a_failure` stays unchanged.
- Settings: add the fallback time and the hourly cap to `llm_onboarding_settings.py` and `llm_onboarding.json` in the same change (the validator needs the exact key set, `:143-147`); keep `trends_hold_days` as an unused key.
- Slice B: the pass record, the registry and the "Trends optional" behaviour are the base B builds on; keep the record schema versioned and tolerant of extra fields.

### Suggested work order inside the single PLAN (work packages)

These are work packages inside one plan, not phases.

- **WP0 Test infrastructure.** OI-1 campaign fixture builder, OI-2 scripted venue transport with recording sleep, OI-7 Brussels clock fixture. No dependencies.
- **WP1 Pass record and guard.** Key registry, record module, table-driven eligibility, keyed calls, central error conversion, the OI-3 guard with OT-01 and OT-02. Depends on WP0.
- **WP2 Store and operator commands.** `requeued` state, held/needs-naming removal, migration, `/requeue` (AC-A7, AC-A17). Depends on WP1.
- **WP3 Trends optional and confirmation.** DP-4 plus the apply precondition change (SG-1) and card text. Depends on WP0 and WP2.
- **WP4 Wikipedia and Wikimedia.** DP-8 and DP-9. Parallel-safe with WP1 and WP7. Needs C2 answered first.
- **WP5 Pass clock and bot log.** DP-6 and DP-3, wiring the record write. Depends on WP1.
- **WP6 `/status` and the digest line.** Depends on WP1, WP2 and WP7 (it reads the venue status file).
- **WP7 Venue job.** DP-10 to DP-13. Independent of the bot half, so it can run in parallel with WP1 to WP5.
- **WP8 Closeout.** Guards, pre-merge commands, OA-01 and OA-02 reviews, deploy-shape check, and the OH-01 and OH-02 checklist for the PC.

## Phase-End Recommendation Gate (I-END)

**Recommended next step: advance to PLAN.** Reason: several approaches were explored per decision point, one candidate is clear for each, and no unmitigated high-risk threat remains. Three items go into PLAN as inputs: SG-1 (apply with no Trends keyword), the stuck-set definition (SG-4) and check C2.

**PLAN strategy (vc-agent-strategy-compare).** Signals present: S3 (several viable directions were surfaced), S6 (secrets in the blast radius: log redaction and Telegram state-changing commands), S7 (more than five files). Not present: S1 (only the `api` package; the launcher and deploy pin are untouched, so I score it lower than the SPEC gate's 4/7), S2 (no public API or auth change), S4 (one plan, not a phase program), S5 (no depth request).

```
Score: 3/7 (S3, S6, S7)
Threshold table: MEDIUM, which points to parallel subagents.
Recommended strategy: Sequential (one agent at a time). Marked recommended.
Why not the table's answer: the Fit rule reserves parallel subagents for 5+ independent items in different file domains. Slice A has two (bot half and venue half), joined by the shared status file. The rules do not force a change; the numeric tier and the Fit rule disagree and Fit wins here.
Agent count: 6 more (PLAN, PVL, EXECUTE on opus, EVL, UP, independent review), 7 with this INNOVATE.
Model: sonnet everywhere except EXECUTE (opus).
Cost guard: not triggered.
```

| Option | Agent count | Fit |
|---|---|---|
| **A Sequential (recommended)** | 6 more | One context holds the coupled record, guard and status work. Matches the owner's approval |
| B Parallel subagents (bot half, venue half) | about 11 (2 plan writers, merge, 2 validators, 2 EXECUTE on opus, 2 EVL, UP, review) | Honest alternative if speed matters; WP7 is independent. Risk: two views of the status file contract |
| C Workflow | about 9 | More structure than an RT2 slice needs |
| D Agent team | about 10 (5 members x 2 rounds) | Coordination cost without need |

Optional deep work offered as choices (none required):
1. A read-only reading of `refresh_attention.py` to settle C1, C2 and C8 before PLAN freezes its file list. Recommended.
2. A short vc-scenario pass on the `/status` text once PLAN fixes its fields.
3. Parallel exploration (I7): not needed.

Questions for the owner, each with a recommended answer:
- **Q1.** Migrated held coins come back at up to 3 a day on top of up to 3 new-coin proposals, so up to 6 cards a day for a few days. Accept? Recommended: yes. The alternative is one shared cap of 3.
- **Q2.** The 07:50 pass blocks `/status` and button presses for its duration (a few minutes up to about 10). Accept for slice A? Recommended: yes; slice A has no concurrency change.
- **Q3.** If the ledger lands after the 09:00 stale pass, should the pass run again? Recommended: no (AC-A14 says once), coins catch up the next day.

## SPEC Gaps

- **SG-1 (AC-A5 vs the apply path).** `Runner.coin_changes` writes a proposed Trends name whenever the coin is not in the owner's file (`llm_onboarding_run.py:506-514`) and fails the apply with "no usable Google Trends keyword" when neither a keyword nor a new Trends entry exists (`:533-535`). AC-A5 says an unconfirmed name is "not applied on approval" and approval "applies everything except that name". Both cannot hold. PLAN must change the precondition and say what a coin without a Trends keyword shows downstream (the existing explicit missing-keyword statuses, `trends_keywords.py:36`, are the expected answer; confirm no committed guard fails on a placed coin without a keyword).
- **SG-2 (AC-A7 vs the daily cap).** "Moved to proposed once, by the first pass" and "delivered under the daily cap, oldest first" conflict unless delivery is scheduled. Proposed reading in DP-5 (cohort `deliver_after`). Needs PLAN's confirmation; Q1 covers the card count.
- **SG-3 (AC-A8 and the resolver caller).** "Never waits for a hand edit" depends on the caller that consumes the resolver's `pending` verdict, which is outside the files SPEC-A lists as in scope (C2).
- **SG-4 (AC-A4 "stuck").** "Blocked, held, needs naming or failed" does not say which skip keys count. Proposed set in DP-7.
- **SG-5 (AC-A14, late ledger).** Behaviour when the ledger arrives after the stale fallback pass is implicit (no second pass).
- **SG-6 (B3 completeness).** `if client is None: return res` (`llm_onboarding_run.py:220-221`) has no key in the 29-branch map. Also no key exists for stages not reached after a provider stop. PLAN adds `run:no_client` (or removes the branch) and records stops.
- **SG-7 (OD-A7 wording).** "Cards delivered at 08:00" is true only for queued items; cards from a 07:50 pass are sent at creation (assumption 3).
- **SG-8 (unverified B4 row).** Kraken `EGeneral:Too many requests` is marked [DIR]; the in-run back-off parameters for rate-limit classes are not specified (C4).

## Brainstorm quality checklist

- [x] At least one core assumption was questioned explicitly: six assumptions challenged, each with evidence (section "Assumptions challenged").
- [x] 2-3 genuinely different approaches were explored: each decision point lists two or three (for example DP-1 A/B/C, DP-6 A/B/C/D, DP-9 A/B/C, DP-10 A/B/C).
- [x] Trade-offs were compared on concrete dimensions: complexity, files touched, delivery risk, Windows operational risk, testability with fakes, and slice B impact appear in each decision point and in the Decision Summary.
- [x] Second-order effects were named: every decision point ends with them, and the cross-cutting ones (single-threaded loop at 07:50, backlog card count, new coins arriving without a Trends keyword) are called out.
- [x] The simplest viable option was identified clearly: marked "Recommended candidate" in each decision point and summarised in "Chosen Approach".
- [x] The user-facing decision summary is ready for PLAN handoff: Decision Summary with all four required sections, work packages, SPEC Gaps, checks for the orchestrator, and the Phase-End gate.

PHASE_COMPLETE: INNOVATE — Decision Summary written

**Status:** DONE_WITH_CONCERNS
**Summary:** Fourteen decision points explored with a recommended candidate each; the OI-3 guard is kept and strengthened (adjacency guard, registry cross-check, conservation test, mutation test). The overall candidate is ready for the owner's go and for PLAN.
**Concerns/Blockers:** (1) Only Read was available (no Grep or Bash), so call-site inventories and the resolver's caller could not be searched. They are listed as checks C1, C2 and C11. (2) SG-1 is a real requirement gap: AC-A5 conflicts with the apply precondition at `llm_onboarding_run.py:533-535`. (3) The 07:50 pass will block the Telegram command loop for its duration (C7 sizes it). (4) No live provider call was made and none is proposed.

---

## Orchestrator review (09-12-26)

**Verdict: accepted for the Phase-End gate.** The Decision Summary has the four required sections. Every decision point compares two or more approaches, vc-predict ran on the overall candidate, and the PLAN strategy was scored with all four options. The OI-3 guard is kept with no allowlist and made stricter (OD-A10). W-1 to W-7, the answer classes and every pre-merge command stay (OD-A11). There is no code and no step plan; the work packages are the optional ordering the protocol allows.

**Spot checks at 8b406b9 (all matched):**
- the client-None return at `llm_onboarding_run.py:220-221` and the Trends apply precondition at `:533-535`;
- quiet hours 23:00 to 07:00 (`telegram_notifier.py:91-94`);
- the single-threaded loop (`llm_onboarding_bot.py:204-219`) and the sweep that runs only in the `elif` branch (`:146-160`);
- the 60-second spacing sleep (`llm_client.py:386-390`);
- the transitions into `held` and `needs_naming` (`llm_onboarding_store.py:20-27`) and the owner pick that moves to `held` (`llm_onboarding_telegram.py:451-457`);
- the strategy skill's threshold table and fit rule (`.claude/skills/vc-agent-strategy-compare/SKILL.md:148`, `:196`).

**Answers to the checks for the orchestrator** (read-only searches the agent could not run):
- **C1 Wikimedia callers.** Two processes and one manual script. The 07:40 launcher calls pageviews in its first step (`refresh_attention.py:213`) and page summaries plus pageview days in its onboarding step (`:718`, `:721`; `onboarding_sources.py:153-155`). The bot calls page summaries only (`llm_onboarding_bot.py:270`). `record_probe.py` is owner-run. No supervisor job calls Wikimedia; the analytics only read stored series (`registry.read_series`).
- **C2 The resolver's pending path.** `_record` (`refresh_attention.py:642-654`) stores a pending verdict with its evidence in `pending.json` and the ledger, and removes the pending entry for any other verdict. If `wiki_verdict` returns an explicit `none` with its reason for every refusal, nothing waits for a hand edit and `refresh_attention.py` needs no change. Two pending cases stay, and both retry on their own: "rate limited; retry next run" (`refresh_attention.py:725`) and "pageviews N of M days" (`onboarding_resolver.py:82`). This settles SG-3 inside the in-scope file.
- **C3 IPv4 and proxies.** httpx 0.28.1 is locked (`api/uv.lock`). Its client sets `allow_env_proxies = trust_env and transport is None`, so a custom transport ignores proxy variables, and `local_address` is a supported transport option. Whether the PC's network allows IPv4 stays OK-5, checked live by OH-01.
- **C4 Kraken error strings.** Still open. A table entry for a string Kraken never sends does no harm. PLAN keeps the two documented strings (OW-8) and leaves the third marked unverified.
- **C5 `attention/_status/`.** It does not exist yet. The pattern exists for Pair Trading (`api/data/pair_trading/sources.py:138`, `cache/pair_trading/_status/<id>.json`), and the new folder follows it.
- **C6 The reason on /system.** It is shown as plain text (`web/components/system/SystemStatusView.tsx:290`), with no closed vocabulary and no length cap on this path. PLAN keeps the reason short and free of verdict words (D-2).
- **C7 The model-call spacing.** Yes, it blocks. `llm_client._pace` sleeps until 60 seconds have passed since the last send (`llm_client.py:386-390`), inside the bot's single loop. A pass with five model calls holds `/status` and buttons for about four to five minutes.
- **C8 The ledger day.** The snapshot date is the UTC date (`refresh_attention.py:852`). From 07:50 to 09:00 Brussels the UTC and Brussels dates are the same in winter and in summer, so the readiness test holds in that window. PLAN compares like with like and states it.
- **C9 Retry-After format.** Still open. The fallback is the existing exponential delay, so either answer is safe.
- **C10 Replacing a file another process reads.** Covered. `cache._replace_atomic` retries `os.replace` up to 12 times on `PermissionError` on Windows (`cache.py:157-168`), and the overlay writer goes through it (`llm_onboarding_overlay.py:350-352`).
- **C11 The `attention_discovery` dataset.** Freshness 3,600 s, stale after 172,800 s, a daily UTC window and a 300 s lead (`dataset_registry.py:388-401`). The supervisor has no per-job timeout (a thread pool of `max_workers`), so a cold run of about 4.5 minutes is fine. The 20-second call timeout and the early stop on repeated network errors bound a venue that hangs.

**One finding the Decision Summary does not cover (R-1, for PLAN).** The 07:40 launcher advances the ledger in its first step (`deploy/run-attention-refresh.ps1:8-12`; `ledger` is in `DEFAULT_SOURCES`, `refresh_attention.py:36`). It then runs categories, exchange volume, Trends, the onboarding step (classify, resolve_wiki, resolve_trends) and Reddit. So "the ledger day equals today" means step 1 is done, not that the launcher is done. A 07:50 pass can overlap the onboarding step, and then two processes call Wikimedia at the same time, which the in-process gate (DP-9 A) cannot serialise. The effect is small: a handful of calls, the two processes write different overlay files (`wiki_articles_auto.json` and `attention_queries_auto.json` against the bot's `wiki_articles.json` and `attention_queries.json`), and approval re-checks titles (V13). PLAN chooses between accepting and documenting the overlap (recommended for RT2, since OD-A7 fixes 07:50) and a read-only end-of-run signal from the launcher, such as today's onboarding log, without changing the launcher.

**SG-1 evidence.** The T180 guard that every Discovery coin has a Trends keyword reads the committed files only, and its live-snapshot test reports a gap without failing (`api/tests/data/attention/test_trends_keyword_guard.py:91`). Relaxing the bot's apply precondition therefore breaks no committed guard, and a placed coin without a keyword reads the explicit `no-entry` status (`trends_keywords.py:36`, `:272-283`). OD-A2 already decides the behaviour, so this is PLAN's to resolve, not the owner's.

**Owner questions from the gate.** Q1 (how many cards a day while the backlog clears) goes to the owner together with the go for PLAN. Q2 (`/status` waits during the morning pass) and Q3 (no second pass after a late ledger) follow from AC-A14 and OD-A7, and are taken as recommended unless the owner objects.

**Next.** PLAN for slice A (vc-plan-agent, sonnet) on the owner's go. Its inputs: this Decision Summary, SG-1 to SG-8, R-1 and the answers above.
