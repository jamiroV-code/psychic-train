# LLM narrative onboarding with Telegram approval: SPEC

- Feature: narrative-mindshare
- Task folder: `process/features/narrative-mindshare/active/llm-narrative-onboarding_07-12-26/`
- Phase: SPEC (requirements only; no approach chosen, no code)
- Date: 07-12-26 (updated 07-12-26 with the owner's answers to all open questions)
- Status: **READY for INNOVATE/PLAN.** All open questions are answered (see "Owner Decisions"). Open Questions is empty, so this SPEC is no longer `SPEC_INTENT_BLOCKED`. A few engineering choices are handed to PLAN with a recommendation (see "Decisions Handed To PLAN"); none of them needs the owner before PLAN starts.
- Inputs: owner intent (relayed by Main, verbatim-derived), owner answers of 07-12-26 (relayed by Main), and the RESEARCH map `agent://NarrativeSystemMap`, re-checked against the repo files cited in Background.

Layout note: the first sections are written for the owner to review in plain language. Everything engineer-facing, including numbered functional requirements, data shapes, validation rules, failure modes, security/legal points and file citations, is in `## Background / Research Findings` (sections B1–B10). Main asked for those in this SPEC, and the SPEC contract puts engineer-only material there. The data shapes describe what each record must hold. PLAN picks the final field names.

---

## Summary

When a new coin has been in the top 100 for 14 days in a row, the site still needs someone to decide which narrative it belongs to, what to search for in Google Trends, and which Wikipedia page tracks it. Today the owner does this by hand-editing several files. This feature hands the first draft to a free AI model. The model reads only public facts about the coin and picks from the narratives that already exist, each described by a one-line definition the owner approved. Software then checks the draft, and the owner gets it as a Telegram message with **Approve** and **Reject** buttons. On approval the home PC stores the decision in its own local "approved choices" files and the site, which the PC serves, picks it up on the next page load: the coin shows up in the right narrative on Discovery, the universe, Pair Trading and the /narrative history pages. Nothing is committed to git, no pull request is opened and there is no manual step. No AI is involved after the proposal. On rejection, a model outage or any failed check, nothing on the site changes. AI reasoning text never reaches the site. The feature has its own switch (off / shadow / live). The narratives "Real-world assets" and the new "Infrastructure" are present in both narrative lists.

## User Stories / Jobs To Be Done

1. **US-1:** As the owner, when a coin has earned its place in the universe (14 days in the top 100), I want a ready-made narrative proposal sent to me, so I don't have to research and hand-edit files for every new coin.
2. **US-2:** As the owner, I want to approve or reject with one tap in my existing Telegram bot, so the decision takes seconds from my phone.
3. **US-3:** As the owner, I want an approved proposal applied everywhere it matters (Discovery, universe, Pair Trading, the /narrative history pages and Google Trends tracking) without editing anything, committing anything or merging anything myself, so the different parts of the site never disagree about a coin.
4. **US-4:** As the owner, I want every proposal to show the evidence behind each choice, and anything unsupported dropped before it reaches me, so I can trust what I approve and nothing made up reaches the site.
5. **US-5:** As the owner, I want the model to pick only from my existing narratives and to raise any idea for a new narrative as a separate note, so my list of narratives stays under my control.
6. **US-6:** As the owner, I want this to cost nothing (no credit card, no Google/Gemini) and to use the AI services within their rules, so the site stays free to run and legally clean.
7. **US-7:** As the owner, when the AI service is down, over its limit or retired, I want a Telegram alert instead of a guess, so a gap is visible rather than silently filled.
8. **US-8:** As the owner, I want my own manual choices to always win over the bot's, so automation never overwrites a decision I made by hand.
9. **US-9:** As the owner, I want a record of every proposal, decision and change, so I can see later why a coin sits where it does and reverse it if needed.
10. **US-10:** As the owner, I want each narrative to have a one-line definition that I approved, so the model judges coins against my meaning of each narrative, not its own.
11. **US-11:** As the owner, I want to turn this feature off, run it as a trial, or let it go live, independently of the coin-onboarding trial switch.
12. **US-12:** As the owner, I want "Real-world assets" and "Infrastructure" to exist in both narrative lists, so both show up on Discovery and on the /narrative history pages.
13. **US-13:** As the owner, when I reject the bot's narrative choice for a coin, I want to pick the right narrative(s) myself from my list right there in Telegram, so the coin still gets placed without editing any file.

## What The User Wants (Behavioral Outcomes)

- A coin that becomes a full universe member, is a normal coin (not a stablecoin, wrapped or staked token, and so on) and is not yet placed in a narrative gets one proposal. Coins already waiting today join the queue too, oldest member first. At most 3 coins are handled per day and at most 20 AI calls are made per day, well under the free limits.
- The model sees only a small evidence pack: the coin's public description and categories from the market-data provider, its Wikipedia summary, the narratives the owner has approved definitions for (each with its one-line definition), and the existing rule-based hint. It does not browse the web.
- **Narrative definitions come first.** The AI drafts a one-line definition for each narrative once, and the owner approves or rejects each in Telegram with the same buttons. A narrative is offered to the model only after its definition is approved. Until at least one definition is approved, no coin proposals run.
- Each coin proposal contains:
  - a primary narrative and up to two secondary narratives, all from the narratives with approved definitions
  - the coin's class
  - the Google Trends name to track, flagged when the coin's name is a common word that needs "crypto" or a similar qualifier
  - the Wikipedia page title
  - a subreddit (shown for information only, never applied)
  - a confidence level; low-confidence proposals are still sent, clearly flagged "low confidence"
  - short quotes from the evidence supporting each choice
  - optionally, a clearly separate idea for a new narrative
- Before anything is sent, software checks the proposal. Bad structure, an unknown narrative, a quote that does not appear in the evidence, a Google Trends name that fails the site's existing checks, or a Wikipedia title that fails the existing Wikipedia checks: the proposal, or that part of it, does not go out as something that can be applied.
- If the Google Trends name cannot be confirmed yet, the proposal waits up to 7 days for confirmation. After that the owner gets a "needs naming" alert with no Approve button.
- The owner receives one readable Telegram message per coin with **Approve** and **Reject**. Taps from anyone else are ignored. Tapping twice, or tapping an old message, never applies anything twice.
- Messages that would arrive during quiet hours (23:00–07:00 Brussels) are delivered at 08:00.
- After Approve (with the switch on "live"), the PC records the choice in its own local approved-choices files. The coin appears in its narrative on every page that uses narratives the next time the page loads, with no restart, rebuild, commit, pull request or AI call. The message updates to say "applied" or explains why it could not be applied. The owner's own settings files in the repo are never changed by the bot.
- **Reject opens a narrative picker.** Tapping Reject on a coin proposal turns the same message into a list of buttons, one per narrative that has an approved definition. Tapping a narrative ticks it (✅) and tapping again unticks it. The list is split into pages if it is too long for one message. Below the list are **Confirm**, **Back** (return to the proposal) and **Reject without placing**.
  - Confirm with nothing ticked does nothing except show the alert "Pick at least one narrative".
  - With more than one ticked, a second step asks which is the primary narrative; the first one ticked is pre-selected.
  - Confirm then applies the owner's pick exactly like an approval: same approved-choices files, same off/shadow/live rules, same mapping to the /narrative history list, noted as "owner-picked via Telegram". The bot's rejected choice and the reject reason are kept in the audit log.
  - The coin's Google Trends name, Wikipedia title and class stay as proposed. If they passed the checks they are applied with the owner's narratives; if the Trends name is not confirmed, the existing hold applies (up to 7 days, then a "needs naming" alert).
  - **Reject without placing** is the old reject: pick a fixed reason, optionally type a note, nothing on the site changes, and the coin is not proposed again automatically.
  - This picker replaces the old "change primary / change secondary" buttons. Definition and search-word proposals keep the plain Reject.
- A proposal with no answer expires after 7 days, including one whose picker is open; an expired coin can be proposed once more.
- **The feature switch** has three settings, independent of the coin-onboarding switch:
  - **off:** nothing runs, no AI calls, no messages.
  - **shadow:** proposals arrive marked SHADOW and Approve only records what would have changed.
  - **live:** Approve changes the site.
- If the main AI service fails, the backup is used. If both fail, the owner gets an alert and no proposal is made. If the configured model has been withdrawn, the owner is told and the feature pauses.
- AI keys are stored like the existing Telegram key and never appear in the repo, logs or messages.
- "Real-world assets" (already in both lists, as `real-world-assets` on Discovery and `rwa` on /narrative) stays in both. "Infrastructure" (today only on Discovery) is added to the /narrative history list. It needs an approved definition like every narrative, and its Google Trends search words are proposed and approved through the same Telegram flow. Until a search word is approved, it is not shown on /narrative. On Discovery it stays hidden until it has enough universe members (the existing minimum-coins rule).
- Some scheduled jobs run on GitHub, not on the PC, and read the narrative files committed to the repo. They cannot see the PC's approved choices. Each such job is either moved to the PC's scheduler (recommended) or documented as not seeing approved placements.

## Flow / State Diagram

### Coin journey (ASCII)

```
[coin enters top 100] --> [watching: counts days in top 100] --(day outside top 100: count resets)--+
                                       |                                                            |
                              14 days in a row                                                      |
                                       v                                                            |
                              [universe member] <-----------------------------------------------------+
                                       |
          {feature switch off?} --yes--> [nothing runs]
                                       | no (shadow or live)
                                       v
          {normal coin? not placed yet? no open/rejected proposal?
           at least one narrative definition approved?} --no--> [skip, no proposal]
                                       | yes (oldest first, at most 3 coins/day, at most 20 AI calls/day)
                                       v
                  [build evidence pack: public description + categories,
                   Wikipedia summary, approved narratives + definitions, rule-based hint]
                                       |
                                       v
             [ask free AI model] --main down--> [ask backup] --both down--> [Telegram alert; no guess; retry next run]
                                       |
                                       v
                       {software checks pass?} --no--> [discarded, reason logged; nothing sent as applicable]
                                       | yes
                                       v
                  {Trends name confirmed?} --no--> [held up to 7 days] --still not--> [needs-naming alert, no Approve]
                                       | yes
                                       v
                       {quiet hours?} --yes--> [deliver at 08:00]
                                       | no
                                       v
              [Telegram message: proposal + evidence + Approve / Reject]
                                       |
              +------------------------+--------------------------------------------+
              |                        |                                            |
          Approve                 Reject --> [same message becomes picker:        no answer in 7 days
              |                        |     narrative toggles ✅ (paged),         (picker open or not)
              |                        |     Confirm / Back / Reject without placing]       |
              |                        |                                            v
              |        +---------------+----------------+-----------------+   [expired; may be
              |        |                                |                 |    proposed once more]
              |     Confirm                          Back      Reject without placing
              |        |                                |                 |
              |  {0 ticked?}--yes--> [alert "Pick at least  [proposal    [fixed reason (+note);
              |        | no          one"; stay in picker]   view again]  record; never auto re-propose]
              |        v
              |  {more than 1 ticked?}--yes--> [primary step: first ticked pre-selected; Confirm / Back]
              |        | no                                     |
              |        v                                        v
              |  [owner pick: owner's narratives + the coin's validated Trends/Wikipedia/class;
              |   bot's rejected choice + reason "wrong narrative" kept in the audit log]
              |        |
              |        +--{Trends name no longer confirmed?}--yes--> [held with the pick; applied when
              |        |                                              confirmed; needs-naming after 7 days]
              v        v
  {switch = shadow?}--yes--> [record only]
              | no (live)
              v
  {re-check against current owner files + approved-choices files OK?} --no--> [apply refused; alert; state failed]
              | yes
              v
  [write PC-local approved-choices files together (or none); owner repo files untouched; no git;
   provenance "owner-approved" or "owner-picked"]
              | --error--> [state failed; nothing half-written; alert]
              v
  [applied: next page load shows coin on Discovery, universe, Pair Trading, /narrative (if mapped), Trends tracking; no AI]
```

### Narrative definition journey (ASCII)

```
[feature switch shadow or live] --> {narrative has an approved definition?} --yes--> [nothing to do]
                                       | no, and no definition proposal open
                                       v
              [AI drafts one line from the narrative name and its current members' public descriptions]
                                       |
                                       v
                       {checks pass? one line, length cap, safe text} --no--> [discarded, logged; retried next run]
                                       | yes
                                       v
              [Telegram message: "Definition for <narrative>" + Approve / Reject (+reason)]
                    |                                    |
                 Approve                              Reject
                    v                                    v
  [stored as approved; narrative now offered    [redrafted on a later run with the reason;
   to the model for coin proposals]              after 2 redrafts: alert, narrative stays excluded
                                                 until the owner re-queues it]
```

### Proposal states (Mermaid)

The same states apply to all three proposal kinds (`coin`, `definition`, `narrative-keyword`); `held` and `needs_naming` apply to `coin` only.

```mermaid
stateDiagram-v2
    [*] --> proposed: eligible item picked (within the daily caps)
    proposed --> invalid: checks fail / schema bad after 1 retry
    proposed --> held: Trends name not yet confirmed
    held --> proposed: next run, Trends name now confirmed
    held --> needs_naming: still unconfirmed after 7 days (alert, no Approve)
    proposed --> sent: checks pass, Telegram message delivered (08:00 if created in quiet hours)
    sent --> approved: allowlisted owner taps Approve
    sent --> picking: coin proposal, allowlisted owner taps Reject
    sent --> rejected: definition/keyword proposal, owner taps Reject (+reason)
    picking --> picking: toggle, page, primary step, reason step (selection persisted)
    picking --> sent: Back from the narrative list (selection discarded)
    picking --> approved: Confirm with 1+ ticked (owner pick, Trends name still confirmed)
    picking --> held: Confirm with 1+ ticked but Trends name no longer confirmed (pick kept)
    held --> approved: Trends name confirmed and an owner pick is stored
    picking --> rejected: Reject without placing (+reason)
    sent --> expired: no decision within 7 days
    picking --> expired: 7 days reached while the picker is open
    approved --> recorded_shadow: switch = shadow (no site change)
    approved --> applied: switch = live, re-check OK, all writes succeed
    approved --> failed: re-check fails or a write fails (nothing half-written)
    invalid --> [*]
    rejected --> [*]
    expired --> [*]
    needs_naming --> [*]
    applied --> [*]
    recorded_shadow --> [*]
    failed --> [*]
```

## Acceptance Criteria (Testable Outcomes)

Every criterion is proven by automated tests that **fake** the AI service and Telegram. No test may contact a live AI provider, Telegram or any other external service (AC-19 enforces this). Scenario names map onto the existing test surfaces listed in B7.

- **AC-1:** Only a coin that has just become a universe member (14 days in a row in the top 100), is a normal coin, is not placed in any narrative (owner file or approved-choices file) and has no open, rejected or applied proposal gets a proposal. Existing unplaced members are queued oldest member first. No more than 3 coins per day (configurable) are handled, and no coin proposal runs while no narrative definition is approved.
  proven by: `llm-onboarding-eligibility` scenario (ledger fixtures: watching for 13 days, member, non-normal class, placed in owner file, placed only in approved-choices file, previously rejected, more eligible coins than the daily cap, zero approved definitions)
  strategy: Fully-Automated
- **AC-2:** The model receives only the evidence pack (description, categories, Wikipedia summary, the narratives with approved definitions and their definitions, rule-based hint) and the list of allowed narrative ids, which contains only narratives with an approved definition. It has no web access, and the pack contains no secrets, chat ids or local paths.
  proven by: `llm-onboarding-evidence-pack` scenario (captured request body from the faked provider checked against an allow-list of fields and a secret/path scan; a narrative without an approved definition is absent from the allowed ids)
  strategy: Fully-Automated
- **AC-3:** A model answer that is malformed, names a narrative that does not exist or has no approved definition, repeats a narrative, or backs a choice with a quote that is not found word for word in the evidence pack is never sent as an applicable proposal. The reason is recorded, and at most one retry happens.
  proven by: `llm-onboarding-validation-rejects` scenario (table of bad answers: invalid JSON, unknown id, id without approved definition, invented quote, duplicate primary/secondary, oversize text, control/bidi characters)
  strategy: Fully-Automated
- **AC-4:** An idea for a new narrative appears in its own clearly marked section of the message and is never written to any site setting or approved-choices file, even after Approve.
  proven by: `llm-onboarding-new-narrative-never-applied` scenario (approve a proposal carrying a suggestion; assert both narrative lists, as loaded with approved choices merged, contain no new narrative)
  strategy: Fully-Automated
- **AC-5:** A Google Trends name is offered for approval only if it passes the site's existing Google Trends checks:
  - valid term or topic
  - a common-word or ambiguous coin name carries a qualifier such as "crypto" (rule T160)
  - not already used by another coin
  - the existing selection check says "use this term" or "use this topic"

  Otherwise the proposal is held (not sent) for up to 7 days waiting for confirmation, then the owner gets a "needs naming" alert with no Approve button, and the Trends part is never applied unconfirmed.
  proven by: `llm-onboarding-trends-gate` scenario (ambiguous-list coin without qualifier, duplicate topic, invalid characters, unverified selection held then needs-naming on day 8, passing term)
  strategy: Fully-Automated
- **AC-6:** A Wikipedia title is offered for approval only if it passes the existing Wikipedia checks (the page exists, is not a disambiguation page and is not used by another coin). A class that disagrees with the site's own class is flagged in the message. A coin the site classes as non-normal gets no proposal.
  proven by: `llm-onboarding-wiki-and-class-crosscheck` scenario (faked Wikipedia answers; class agree, disagree and non-normal fixtures)
  strategy: Fully-Automated
- **AC-7:** The Telegram message shows the coin, each proposed choice with its evidence quotes, the confidence (with a "low confidence" flag when low), any flags, the SHADOW label when the feature switch is `shadow`, the model used, the expiry, and the Approve and Reject buttons (no "change primary/secondary" buttons). It never exceeds Telegram's message size limit, never contains a key or a local path, and every button's data, on every picker page and step, is at most 64 bytes.
  proven by: `llm-onboarding-message-format` scenario (golden message for a fixture proposal; low-confidence fixture; longest-allowed proposal still fits; redaction check)
  strategy: Fully-Automated
- **AC-8:** Only button taps and replies from the allowlisted chat and owner account are acted on. Every other update is ignored and logged without its content.
  proven by: `llm-onboarding-allowlist` scenario (faked updates from a foreign chat, a foreign user in the right chat, and a forwarded message)
  strategy: Fully-Automated
- **AC-9:** Tapping Approve twice, receiving the same update twice, restarting mid-way, or tapping a button on an expired or already-decided proposal applies changes at most once. A late tap gets a "no longer open" answer.
  proven by: `llm-onboarding-idempotent-callbacks` scenario (duplicate update ids, double tap, restart between approve and apply, expired proposal)
  strategy: Fully-Automated
- **AC-10:** After Approve with the switch on `live`, the approved choices are written to the PC-local approved-choices files only. On the next request, with no restart, rebuild, git operation or AI call:
  - the Discovery/universe/Pair Trading narrative loader lists the coin under the approved narrative(s)
  - the /narrative history loader lists it under the matching history narrative per the correspondence table (`ai-data-compute→ai`, `real-world-assets→rwa`, `layer-2→l2s`, `memecoins→memecoins`, `infrastructure→infrastructure`); an unmatched primary is Discovery-only and the message says "not tracked on /narrative history"
  - its Google Trends and Wikipedia names are in the merged keyword/article maps
  - the owner's repo files (`attention_narratives.json`, `narratives.json`, `trends_keywords.json`, `wiki_articles.json`, `attention_queries.json`) are byte-identical to before.
  proven by: `llm-onboarding-apply-end-to-end` scenario (real readers re-read the merged settings in an isolated data folder; owner files hashed before and after; provider client replaced by a fake that fails the test if called after approval; a `subprocess`/git spy fails the test if invoked) plus the existing narrative E2E page spec run against a seeded copy with an approved-choices file present
  strategy: Hybrid (automated integration gate plus seeded browser check)
- **AC-11:** If any write fails part-way, or the owner files or approved-choices files changed between sending and approving so the proposal no longer fits, nothing is left half-written. The proposal ends in "failed" and the owner gets an alert.
  proven by: `llm-onboarding-apply-atomic` scenario (inject a failure on the second approved-choices write; owner edits a repo file between send and approve; assert all files are byte-identical to before)
  strategy: Fully-Automated
- **AC-12:** "Reject without placing" (coin) or Reject (definition/keyword), with a fixed reason and with or without a typed note, changes no site setting or approved-choices file, stores the reason, and the coin is not proposed again automatically. The owner can re-queue it by command.
  proven by: `llm-onboarding-reject` scenario (each fixed reason; typed note sanitised; `requeue` re-admits the coin)
  strategy: Fully-Automated
- **AC-13:** The feature switch is independent of the coin-onboarding `shadow`/`enforce` switch:
  - `off`: no model call, no message, no state change; taps on earlier messages are answered "feature is off" and change nothing.
  - `shadow`: messages are marked SHADOW; Approve records the decision and the changes it would have made, and writes no approved-choices file.
  - `live`: Approve writes the approved-choices files.

  Each setting behaves the same whichever value the coin-onboarding switch has.
  proven by: `llm-onboarding-feature-switch` scenario (same fixture under off/shadow/live crossed with onboarding shadow/enforce; compare files, sent messages and provider-call counts)
  strategy: Fully-Automated
- **AC-14:** When the main AI service fails (error, timeout, over limit), the backup is used. When both fail, the owner gets a Telegram alert, no proposal is created, and the item is retried next run. The daily call budget (20, configurable) and the per-coin call cap (2) are never exceeded, across all proposal kinds.
  proven by: `llm-onboarding-provider-fallback` scenario (fake main returns 429/5xx/timeout; fake backup fails or succeeds; budget counter at limit shared by coin and definition calls)
  strategy: Fully-Automated
- **AC-15:** Before each run the configured model is checked for availability on its provider. If it is missing or withdrawn (for Cloudflare, HTTP 410 / error code 5028 "deprecated", seen at the check or on a call), the client falls back to the next provider and the owner gets a Telegram alert. If no provider is usable, the run makes no proposals.
  proven by: `llm-onboarding-model-availability` scenario (faked model list without the configured id; faked 410/5028 answer on the main model → fallback used + alert; every provider unavailable → alert, no proposal)
  strategy: Fully-Automated
- **AC-16:** AI keys come from the protected key file or the environment only. They never appear in the repo, in logs, in Telegram messages or in stored proposals, and log/message redaction covers them.
  proven by: `llm-onboarding-secret-redaction` scenario (key set in env; force errors that echo the request; scan logs, store and messages) plus a deploy-script shape test mirroring the existing Telegram key-script tests
  strategy: Fully-Automated
- **AC-17:** Every proposal keeps an append-only history of its state changes with time, actor (system or owner) and reason, plus the evidence pack and model identity behind it. This survives restarts, and a restart never sends the same proposal twice.
  proven by: `llm-onboarding-audit-trail` scenario (walk a proposal through every state with a restart in between; verify history order and a single send)
  strategy: Fully-Automated
- **AC-18:** The approved-choices files gain only the approved choices plus a short provenance note (for example "owner-approved via Telegram, proposal <id>, <date>"). No AI reasoning, quotes or confidence text is ever written into them or into any file the site renders. Approved definitions feed only the model prompt and are not rendered on the site.
  proven by: `llm-onboarding-no-reasoning-on-site` scenario (scan written approved-choices files for proposal quote text)
  strategy: Fully-Automated
- **AC-19:** No automated test contacts a live AI provider, Telegram or any external service. A guard fails the suite if code under test opens a network connection. A tooling guard fails if the feature's code runs git or any subprocess.
  proven by: `llm-onboarding-no-live-calls` guard (existing network-denial helper applied to every new test module, plus a tooling guard that new provider/Telegram calls exist only in their single allowed modules and that the feature's modules import no `subprocess` and never call git)
  strategy: Fully-Automated
- **AC-20:** Owner choices always win, in the order owner repo file > PC approved-choices file > bot resolver overlay. If the owner placed the coin, named its Trends term or named its Wikipedia page by hand, that part of the proposal is dropped, the owner's files are never written by the bot, and an approved choice that later conflicts with a new owner entry is ignored by the loaders (the owner entry is shown).
  proven by: `llm-onboarding-owner-wins` scenario (owner entry created before send, between send and approve, and after apply)
  strategy: Fully-Automated
- **AC-21:** Each narrative gets at most one open definition proposal. The draft is one line, within the length cap and sanitised, and the message offers Approve and Reject (fixed reasons plus optional note). Approve stores the definition in the PC-local definitions file in both `shadow` and `live` (definitions only feed the model prompt). Reject leads to a redraft on a later run with the reason given to the model, at most 2 redrafts, then an alert, and the narrative stays excluded until the owner re-queues it. A narrative without an approved definition is never offered to the model for a coin proposal.
  proven by: `llm-onboarding-definitions` scenario (draft → approve; draft → reject → redraft → reject → reject → alert; coin proposal run with mixed approved/unapproved definitions)
  strategy: Fully-Automated
- **AC-22:** "Real-world assets" and "Infrastructure" exist in both narrative lists:
  - Discovery list: `real-world-assets` and `infrastructure`.
  - /narrative history list: `rwa` and `infrastructure`.
  - Correspondence table: `real-world-assets→rwa` and `infrastructure→infrastructure`.

  The `infrastructure` history entry is not shown on /narrative and not snapshotted until it has at least one approved Trends search word. Once a search word is approved, it is shown with no manual step. On Discovery, `infrastructure` follows the existing minimum-coins visibility rule.
  proven by: `llm-onboarding-narrative-presence` scenario (load both lists with and without an approved keyword for `infrastructure`; Discovery memberships with fewer and with at least `min_coins` in-universe members) plus an update to `test_narrative_config.py` for the history entry without a keyword
  strategy: Fully-Automated
- **AC-23:** A Google Trends search word for a history narrative (`narrative-keyword` proposal) is offered only if it passes the existing Trends term/topic checks and is not used by another narrative. The message states that the first approved search word becomes the narrative's permanent history key. An owner-written keyword in `narratives.json` always wins over an approved one.
  proven by: `llm-onboarding-narrative-keyword` scenario (invalid term, duplicate across narratives, owner keyword present, approved keyword makes `infrastructure` live)
  strategy: Fully-Automated
- **AC-24:** The approved-choices files live in a location that no GitHub workflow writes or commits and that a repo update on the PC never overwrites.
  proven by: `llm-onboarding-overlay-location` tooling guard (the resolved approved-choices directory is outside every path `git add`ed in `.github/workflows/*.yml` and is gitignored or outside the checkout)
  strategy: Fully-Automated
- **AC-25:** Every scheduled job in the B1a inventory that reads the narrative lists, Trends names or Wikipedia names is either registered on the PC scheduler, where it sees the approved choices, or listed in the deploy README as "does not see approved placements" with the effect stated.
  proven by: `llm-onboarding-consumer-inventory` tooling guard (each workflow step whose script imports the narrative/keyword/article loaders is matched against the PC task list or the documented exceptions)
  strategy: Fully-Automated
- **AC-26:** A message created during quiet hours (23:00–07:00 Brussels) is delivered at 08:00, not before; its 7-day expiry counts from delivery.
  proven by: `llm-onboarding-quiet-hours` scenario (frozen clock at 23:30, 06:59, 07:30 and 08:00 Brussels, across a DST change)
  strategy: Fully-Automated
- **AC-27:** Tapping Reject on a coin proposal edits the same message into the narrative picker:
  - one toggle button per Discovery narrative id with an approved definition, and no others
  - a tap ticks (✅) or unticks a narrative, and the ticked set is persisted
  - more narratives than fit on one page are split into pages with Prev/Next
  - Confirm, Back and Reject without placing are present on every page
  - Back returns to the proposal view in state `sent`
  - a tick beyond the V3 cap is refused with an alert

  proven by: `llm-onboarding-picker-toggle` scenario (mocked Telegram; tick, untick, re-tick; more narratives than one page; selection survives a page change and a restart; Back; narrative without approved definition absent; every callback_data ≤ 64 bytes)
  strategy: Fully-Automated
- **AC-28:** Confirm with nothing ticked writes nothing, keeps the picker open and answers the callback with the alert "Pick at least one narrative".
  proven by: `llm-onboarding-picker-empty-confirm` scenario (mocked Telegram; assert `answerCallbackQuery` with `show_alert`, unchanged state and files)
  strategy: Fully-Automated
- **AC-29:** With exactly one narrative ticked, Confirm makes it the primary. With more than one ticked, Confirm shows a primary step with the first ticked pre-selected. The owner can choose another primary or go Back to the list with the selection kept. The final Confirm records the chosen primary and the rest as secondaries.
  proven by: `llm-onboarding-picker-primary` scenario (mocked Telegram; one ticked; three ticked with default primary; three ticked with changed primary; Back from the primary step)
  strategy: Fully-Automated
- **AC-30:** A confirmed owner pick is applied exactly like an approval:
  - The same approved-choices files and the same switch rules apply: `shadow` records `would_apply` only, `live` writes.
  - The same correspondence mapping to the history list applies.
  - Provenance is "owner-picked via Telegram <date>, proposal <id>".
  - The coin's validated Trends name, Wikipedia title and class are applied unchanged. A Trends name that is no longer confirmed at Confirm puts the pick on the 7-day hold, then the needs-naming alert.
  - The audit log keeps the bot's rejected primary/secondaries and the reason `wrong-narrative`.
  - The approved-choices files contain no AI text (AC-18).

  proven by: `llm-onboarding-picker-apply` scenario (same fixture under shadow and live; mapped and unmapped picked primary; Trends verdict flipped before Confirm → held, then applied on confirmation, and needs-naming after 7 days)
  strategy: Fully-Automated
- **AC-31:** The picker keeps the existing safety rules:
  - Confirm tapped twice or delivered twice applies once; the second tap gets "no longer open".
  - A tap carrying an older step's nonce is refused.
  - Taps from a foreign chat, or from a foreign user in the right chat, are ignored and logged without content.
  - A picker still open when the proposal's 7 days run out ends in `expired`; its message is edited to "expired", and later taps change nothing.

  proven by: `llm-onboarding-picker-safety` scenario (mocked Telegram; double Confirm, duplicate update id, stale nonce, foreign chat, foreign user, frozen clock past expiry mid-selection)
  strategy: Fully-Automated

Residual, not an acceptance gate: a one-time live walkthrough by the owner (a real definition and a real coin proposal, each on a real phone tap) before switching the feature to `live`. This is an Agent-Probe/owner check. Tests cannot do it because live provider calls from tests are forbidden.

## In Scope (source changes for EXECUTE)

Listed so the owner sees every repo file the feature changes; PLAN confirms the exact list.

- New feature code: model client, evidence pack, validation, proposal store, Telegram send/receive (inside the Telegram module), apply-to-approved-choices, feature switch and settings, operator commands.
- Narrative loaders (`api/analytics/attention/narratives.py`, `api/analytics/narrative/narrative_config.py`) and the Trends/Wikipedia/query loaders merge the PC-local approved-choices files with owner-file precedence. The narrative file hash used by Discovery snapshots covers them too.
- `api/data/narratives.json`: add the `infrastructure` history entry (`id: "infrastructure"`, `label: "Infrastructure"`, coins seeded from the Discovery `infrastructure` members `LINK, QNT, FIL, ZRO`, no keyword until one is approved; see P-3). `rwa` stays as is.
- `api/data/attention_narratives.json`: no change needed, because `real-world-assets` and `infrastructure` already exist (B1).
- The correspondence table (in the feature settings) with `infrastructure→infrastructure` added to the owner-accepted pairs.
- `api/data/attention/coingecko_attention.py::fetch_coin_detail` keeps the coin description.
- Deploy: new key script(s) and loader, and PC scheduler registration for any job moved to the PC (P-1).
- Tests and tooling guards listed in the acceptance criteria. Deploy README, architecture context and changelog updated.
- Any `.github/workflows/` change needed by P-1 only with the owner's explicit approval at PLAN.

## Out Of Scope

- Merging the two narrative settings (Discovery/universe/Pair Trading vs /narrative history) into one. This is recorded as a follow-up risk (B9).
- Creating new narratives automatically. Suggestions are shown and stored, never applied. (`infrastructure` in the history list is an owner-requested source change, not an automatic one.)
- Any AI involvement after the proposal: in applying, in rendering, or as text shown on the site.
- Web search, browsing or tool use by the model.
- Paid AI services, anything needing a credit card, and Google/Gemini models.
- A public webhook or opening the home PC to the internet (Telegram is reached by outbound polling only).
- **Any git operation by the bot:** no commit, branch, push or pull request. Approved choices stay on the PC.
- Writing to the owner's repo settings files at runtime.
- Re-placing or re-classifying coins that are already placed, and removing coins (the existing reverse tool still covers removal).
- Changing how coins enter or leave the universe (the 14-day rule, exit band, classes).
- Applying the subreddit choice to the Reddit collectors (shown for information only).
- Free-text editing of proposal fields in Telegram (only the Reject narrative picker, fixed reject reasons and an optional typed note).
- Showing narrative definitions on the site.
- Changes to GitHub workflow files, unless the owner explicitly approves them at PLAN (P-1).

## Constraints

**Owner-stated**
- The AI must be free: no credit card, legal use. Google/Gemini is excluded. Provider, model and address live in settings, not code. **Provider order (owner-verified 07-12-26, replaces every earlier order):** Cloudflare Workers AI on the free Workers plan (10,000 neurons/day, production use allowed, no training on inputs), through the OpenAI-compatible endpoint `https://api.cloudflare.com/client/v4/accounts/{account_id}/ai/v1/chat/completions` with a Bearer token.
  - **Main:** `@cf/qwen/qwen3.8-27b`, by the owner rule "pick the model with the highest reasoning" among free-plan models (paid-only kimi-k2.6/k2.7, glm-5.x, deepseek-v4*, inkling excluded; Kimi K2.5 deprecated). Evidence: LLM Stats Score 43.0 vs gpt-oss-120b 27.9 and Nemotron 3 Super 25.7 (https://llm-stats.com/models/compare/gpt-oss-120b-vs-qwen3.8-27b, https://llm-stats.com/models/compare/nemotron-3-super-120b-a12b-vs-qwen3.8-27b); the Artificial Analysis Intelligence Index v5.0 lists Qwen3.8 27B (x-high) at 20.1. These scores were relayed by Main and not re-fetched here.
  - **Confirmed by the owner probe of 2026-12-07.**
    - Plain call: valid JSON after stripping leading blank lines; 4.7 s, 158/171 tokens.
    - Strict `json_schema`: schema-conformant; 4.7 s, 158/196 tokens.
    - Test coin ONDO came back with primary `real-world-assets` and secondary `layer-1` (correct).
    - The client strips surrounding whitespace before parsing, and nothing else.
  - **Fallback:** `@cf/openai/gpt-oss-120b`, verified with strict `json_schema`.
  - OpenRouter and every Nemotron endpoint are removed. NVIDIA's API Trial Terms forbid production use of its free hosted endpoint.
  - No provider is restricted by mode: `shadow` is only an owner rollout step.
- Quality must not degrade. No false reasoning reaches the site, and anything unverifiable is held or dropped, never guessed.
- The owner decides through the existing Telegram bot. After approval the system applies changes on its own, with no AI and no manual step ("should go smooth without too much manual handling"). No pull request per approval.
- Narratives come only from the existing list, and only those with an owner-approved definition. A new-narrative idea is a separate flagged field.
- At most 3 coins per day and at most 20 AI calls per day.
- The feature has its own off / shadow / live switch.
- "Real-world assets" and "Infrastructure" exist in both narrative lists.
- The site is personal and non-commercial; sending public coin data to the free AI endpoints is acceptable (D-5).

**System / process (from the repo)**
- Never push to main. The bot therefore makes no git changes at all; approved choices live only on the PC.
- Telegram's address may appear only inside the existing Telegram module (architecture invariant 5, enforced by a tooling guard).
- Every write to stored settings or state must use the repo's atomic write helpers (architecture invariant 4: `cache._atomic_write_json` and siblings, paths from `cache.cache_root()` / `cache.data_root()`).
- Secrets are stored as on the existing Telegram key: a Windows-protected key file written by a one-time setup script, loaded into the environment at start, never in the repo or logs.
- The feature switch is separate from the coin-onboarding shadow/enforce switch (currently `shadow`), and neither changes the other.
- The site re-reads narrative settings when they change on disk, so no restart or rebuild may be required. This must hold for the approved-choices files too.
- Placing a coin already requires that the coin has usable source entries, including a Google Trends name (existing owner-approve tool and narrative property tests). With approved choices merged, this must still hold.
- `narratives.json` entries currently need a non-empty keyword list even when disabled (B1). The `infrastructure` history entry has no keyword until one is approved (P-3).
- Telegram limits: 4,096 characters per message and 64 bytes of data per button.
- The home PC sits behind Tailscale with no public address, so inbound Telegram must use outbound polling, and only one poller may run per bot token.
- The PC serves the site, so a change on the PC is live for the owner without any deploy.
- Tests must be isolated: no live provider calls, isolated data folder, and the existing Telegram-environment clearing.

**Technical (from research)**
- Free model rosters change without notice, so model availability must be checked at run time.
- The market-data detail fetch used by onboarding currently throws the coin description away (it keeps categories, name and platform). Feeding the description to the model needs that fetch to keep it.
- The existing narratives have only an id and a name, no definitions. Definitions are drafted by the AI and approved by the owner (D-3).
- The existing bot overlays (`*_auto.json`) are written by the GitHub job and committed (`git add -f api/data/cache/attention/`). PC-owned approved-choices files must therefore be separate files in a separate location (AC-24).

## Owner Decisions (07-12-26)

These replace the former open questions OQ-1 to OQ-13. The owner gave all answers through Main.

- **D-1 Sync (was OQ-1).** The owner refuses a pull request per approval, and the repo rule forbids pushing to main, so the bot never commits to git. Approved choices live as PC-owned runtime files (approved-choices overlays) under the data/cache root, the same pattern as `trends_keywords_auto.json`. Owner-curated repo files still win. The API and site read them at request time, and the PC serves the site, so approval → live needs zero manual steps. GitHub-hosted jobs that read the committed narrative files cannot see these overlays. They are identified in B1a, and each must either run on the PC or be documented as not seeing overlay placements. Which jobs move is a PLAN decision (P-1), with the recommendation "move the overlay-dependent jobs to the PC scheduler".
- **D-2 Correspondence (was OQ-2).** Accepted: `ai-data-compute→ai`, `real-world-assets→rwa`, `layer-2→l2s`, `memecoins→memecoins`. D-7 adds `infrastructure→infrastructure`. Every other Discovery narrative is Discovery-only.
- **D-3 Definitions (was OQ-3).** The AI drafts a one-line definition per narrative once. The owner approves each through Telegram with the same approve/reject flow (new proposal kind `definition`). No coin proposal runs for a narrative without an approved definition.
- **D-4 Switch (was OQ-4).** The feature has its own switch: `off` / `shadow` (record only) / `live`, independent of the coin-onboarding shadow/enforce switch.
- **D-5 Privacy and use (was OQ-9).** Acceptable. The site is personal and non-commercial (owner's decision). Prompts contain public data only.
- **D-6 Other defaults accepted:**
  - unconfirmed Trends name: 7-day hold, then a needs-naming alert (was OQ-5)
  - low-confidence proposals are sent, flagged (was OQ-6)
  - Telegram edits are limited to choices from the list, plus fixed reject reasons (was OQ-7; the "change primary/secondary" buttons are replaced by the D-8 picker)
  - subreddit is information only (was OQ-8)
  - 7-day expiry; rejected coins are not re-proposed (was OQ-10)
  - current unplaced members are included, oldest first (was OQ-11)
  - quiet-hours delivery at 08:00 (was OQ-12)
  - at most 3 coins/day and at most 20 calls/day (was OQ-13)
- **D-7 New narratives in both lists (new request).**
  - `real-world-assets` (Discovery) and `rwa` (history) already exist; the requirement is that both stay and stay mapped.
  - `infrastructure` exists on Discovery only and is added to the history list as an EXECUTE source change. It needs an approved definition, its Trends search words are proposed through the same flow (new proposal kind `narrative-keyword`), and the Discovery `min_coins` visibility rule applies.
- **D-8 Reject opens a narrative picker (owner change request, relayed by Main).**
  - Rejecting a coin proposal turns the message into a multi-select picker of the Discovery narratives with approved definitions, with toggles (✅), pages when needed, Confirm (alert if nothing is ticked), Back and Reject without placing.
  - With more than one ticked, a second step picks the primary (default: the first ticked).
  - The pick is applied like an approval, with provenance "owner-picked via Telegram". The bot's rejected choice and the reject reason go to the audit log.
  - The coin-level fields (Trends name, Wikipedia title, class) are kept. If they passed validation they are applied; otherwise the needs-naming hold applies.
  - Reject without placing is the old reject. The picker replaces "change primary/secondary".
  - The same allowlist, idempotency and 7-day expiry rules apply, and a selection in progress expires with the proposal.

## Decisions Handed To PLAN

Engineering choices, not owner questions. PLAN decides each and records the choice. Any choice that touches `.github/` needs the owner's explicit approval at PLAN.

- **P-1 GitHub-hosted consumers (from D-1). Decided at INNOVATE/PLAN (07-12-26); the PC attention refresh is now a REQUIREMENT, not a recommendation (see B1 correction F2).** The PC never receives GitHub's committed attention data, so the coin ledger FR-1 reads is frozen on the PC unless the PC produces it. The `attention-refresh.yml` steps (wikipedia, coingecko, universe, ledger, signals, categories, classify, resolve_wiki, resolve_trends, trends) MUST run on the PC as a Windows scheduled task (`mysite-attention-refresh`), with the same commands as the workflow, writing to the PC data/cache root. `record_probe.py` MUST NOT run on the PC (it writes the tracked `api/data/attention/probe_records.json` and would block the auto-pull). `narrative-snapshot.yml` needs no move: the PC already runs it in-process as the scheduler dataset `narrative_proxies` (F3). The reddit step stays on GitHub (information only). No `.github/` change; the GitHub jobs become documented duplicates whose output the PC does not serve.
- **P-2 Overlay location and names (from D-1, AC-24).** Approved-choices files are separate from the Actions-written `*_auto.json` overlays, resolved through `cache.cache_root()`/`cache.data_root()`, outside every path a workflow commits, and safe from repo updates on the PC. Recommendation: a dedicated directory under the external data root.
- **P-3 History entry without a keyword (from D-7).** `narrative_config._validate_entry` skips any entry without keywords, even a disabled one. Choose how `infrastructure` sits in `narratives.json` before its keyword is approved. Recommendation: an explicit "pending keyword" marker that the loader treats as not live until an approved keyword exists in the approved-choices files. The entry must not use a placeholder keyword, because the first keyword is the permanent archive key.
- **P-4 Secondary placements on Discovery.** Confirm against `narratives.validate` that `primary:false` entries are allowed for approved secondaries; otherwise approve the primary only.

## Open Questions

None. All former questions are answered in "Owner Decisions". Engineering choices left to PLAN are listed under "Decisions Handed To PLAN".

## Background / Research Findings

### B1. Current system (verified 07-12-26)

- **Entry into the universe:** `api/data/attention/coin_ledger.py`, with `STATES = ("watching","member","inactive")`, `TOP = 100` and `advance()`. A coin turns `member` when `consecutive_top100 >= settings.probation_days`. Settings are in `api/data/coin_onboarding.json` (`mode:"shadow"`, `probation_days:14`, `resolver_max_coins_per_run:5`, `classify_max_coins_per_run:15`) and validated by `api/data/attention/onboarding_settings.py` (`MODES=("shadow","enforce")`, `CLASSES=("normal","stablecoin","wrapped_staked","commodity_backed","tokenized_fund")`). Enforcement only applies under `mode=="enforce"` (`api/analytics/attention/universe_classes.py`). Onboarding runs **on GitHub Actions** in `.github/workflows/attention-refresh.yml`, step "Onboard new coins (shadow mode)", `--sources classify,resolve_wiki,resolve_trends`, and is committed to the repo (D-1, B1a).
- **Rule-based hint today:** `api/data/attention/narrative_proposals.py::build(ledger, snapshot, id_map, placed)`. It maps CoinGecko categories through `api/data/attention_narrative_id_map.json` for `member` + `normal` + unplaced coins and writes `narrative_proposals.json` with no status and overwrite-only. It "never changes placement". `refresh()` uses `web_queries.placed_symbols()`.
- **Class:** `api/data/attention/coin_class.py::classify` / `resolve` (owner lists, then `confirmed_classes`, then auto).
- **Discovery/universe/Pair Trading narratives:** `api/data/attention_narratives.json` has keys `status`, `as_of` and `narratives[{id,name,coins[{symbol,primary,note?}]}]`. There are 11 ids (`majors-store-of-value, layer-1, layer-2, defi, memecoins, ai-data-compute, real-world-assets, privacy, payments-settlement, infrastructure, exchange-tokens`) and **no definitions**. `real-world-assets` (line 301) and `infrastructure` (line 369, coins `LINK, QNT, FIL, ZRO`, all primary) are present. The loader is `api/analytics/attention/narratives.py` (`load_narratives`, which reads the file on every call; `ID_RE`, `SYMBOL_RE`, `file_sha`). `memberships(universe, min_coins, doc)` hides a narrative with fewer than `min_coins` in-universe members ("listed, not scored"); `discovery.py` gets `min_coins` from `min_narrative_coins(cfg)`. Placed symbols come from `api/data/attention/web_queries.py::placed_symbols`. Snapshot hashes fold in `narratives.file_sha()` (`api/analytics/attention/signal_snapshots.py`), so applying a change shows as "config-changed" on the next snapshot. That is expected.
- **History narratives:** `api/data/narratives.json` (version 2) has `{id,label,keywords,coins[],enabled}` and 4 ids: `ai`, `rwa` (label "Real World Assets", keywords `RWA crypto`, `tokenized real world assets`), `l2s`, `memecoins`. There is **no `infrastructure`**. It is loaded by `api/analytics/narrative/narrative_config.py` (`load_all_narratives` with an mtime cache and last-known-good fallback, `load_narratives`, `narratives_for_coin`, `primary_keyword`, `coins_for`). `_validate_entry` skips any entry whose `keywords` is missing or empty, **including disabled entries** (P-3). The file comment says the first keyword is the permanent pytrends/reddit archive key.
- **Owner approve tool (prints only):** `api/scripts/onboarding_approve.py` refuses unless the narrative exists, the coin is an unplaced `member`, and the coin has a query entry and a `topic`/`term` keyword (`trends_keywords.keyword_status`). The apply step must enforce the same preconditions against the merged (owner + approved) view.
- **Trends names:** the owner file is `api/data/trends_keywords.json` (with `_ambiguous`, which includes `NEAR`, `SUI`'s qualified term `"sui crypto"` and notes citing rule T160). The loader is `api/data/attention/trends_keywords.py`: `is_valid_term`, `is_valid_topic`, `validate`, and the overlay `OVERLAY_NAME="trends_keywords_auto.json"` at `overlay_path() = cache.CACHE_ROOT/attention/onboarding/` ("owner file always wins"; `approved`/`no-keyword` entries refused from the overlay), `load_merged`, `safe_load_merged`. Candidates come from `api/data/attention/trends_candidates.py` (`QUALIFIERS`, `candidate_groups`, `NEEDS_QUALIFIER`). Verdicts come from `api/data/attention/trends_select.py` (`VERDICTS = use-term, use-topic, needs-approval, needs-owner, waking-up, untested`; `select`).
- **Wikipedia names:** the owner file `api/data/wiki_articles.json` maps symbol to title. The overlay `wiki_articles_auto.json` is merged by `api/data/attention/onboarding_resolver.py::merge_wiki`, and the strict checks are in `wiki_verdict`. The fetcher is `api/data/attention/onboarding_sources.py::fetch_wiki_page` (REST summary, extract capped at `TEXT_MAX=600`).
- **Queries:** `api/data/attention_queries.json` (per-coin `name`; subreddits are one **global** list) plus the overlay `attention_queries_auto.json` (`web_queries.OVERLAY_NAME`).
- **Where existing overlays live (corrected 07-12-26 after INNOVATE):** `onboarding_store.root()` and `trends_keywords.overlay_path()` use `cache.CACHE_ROOT / "attention" / "onboarding"`. `CACHE_ROOT` defaults to `api/data/cache` inside the checkout, but on the PC `start-api.ps1` exports `SCREENER_CACHE_ROOT` from `%LOCALAPPDATA%\my_site\deploy.psd1` (`DataRoot`/`CacheRoot` = `C:\Users\jamir\AppData\Local\my_site\data[\cache]`), outside the checkout. `attention-refresh.yml` force-adds and commits `api/data/cache/attention/` (lines 158, 280), but **nothing copies those commits into the PC cache root**:
  - **F2:** `Invoke-StageAPull` only runs `git pull --ff-only` and never touches the cache; `gh_snapshot_sync` merges onchain/narrative points only and has no caller. The PC's `attention/onboarding/ledger.json`, `coingecko/`, `wikipedia/` and `signals/` were last written 2026-12-06T16:19:55Z (the one-time migration copy). So the GitHub `*_auto.json` overlays and the coin ledger do **not** arrive on the PC; the ledger FR-1 reads is frozen there and Discovery on the PC is stale. The PC attention refresh (P-1) is therefore required for this feature.
  - **F3:** the /narrative snapshot already runs on the PC inside the API process (scheduler dataset `narrative_proxies`, `dataset_registry.py:372-386` → `snapshot_narrative.run_snapshot`), reading `narrative_config`. `pytrends` is not installed in `api/.venv`, so its pytrends part silently degrades (`pytrends_adapter.py:20-23,55-57`). Owner decision 07-12-26: add `pytrends==4.9.2` to the api project dependencies so the in-process snapshot and `backfill_pytrends_history.py` accrue Trends data on the PC; the adapter's degrade path stays (upstream is archived).
- **Market-data detail:** `api/data/attention/coingecko_attention.py::fetch_coin_detail` keeps only `{categories, name, asset_platform_id}`. The description is discarded today.
- **Bot state store:** `api/data/attention/onboarding_store.py` provides `root()` (`<cache>/attention/onboarding`), `write_json`, `read_json`, `append_log` (append-only daily log), and `sanitize` (strips control/bidi characters, caps text).
- **Telegram:** `api/data/telegram_notifier.py` (`TelegramNotifier`, `TELEGRAM_API_BASE`, `TELEGRAM_MAX_MESSAGE_LEN=4096`, `SECRET_ENV_VARS`, `redact_secrets`, `suppress_httpx_info_logs`, quiet hours 23–07 Brussels) is send-only. There is no `getUpdates`, callback or inline keyboard anywhere. Secrets are written by `deploy/set-telegram-key.ps1` (DPAPI `%LOCALAPPDATA%\my_site\telegram.dat`) and loaded by `deploy/_common.ps1::Import-TelegramConfig`. A second precedent is `deploy/set-lse-key.ps1`.
- **PC scheduler precedent:** Windows Task Scheduler tasks registered by `deploy/register-tasks.ps1`, `deploy/register-collector-tasks.ps1` (daily doctor at a set time), `deploy/register-route-feeder-task.ps1` and `deploy/pair-trading/register-archive-task.ps1` (daily 12:00), all `Register-ScheduledTask -Force`, Limited, no elevation.
- **Invariants:** `process/context/architecture.md` items 4 (atomic writes via `cache._atomic_write_json` etc.; paths via `cache.cache_root()`/`cache.data_root()`) and 5 (`api.telegram.org` only in `telegram_notifier.py`), enforced by `api/tests/tooling_guards/test_freshness_coverage_guards.py`.
- **No LLM client exists in app code.**

### B1a. GitHub-hosted consumers of committed narrative/name files (inventory for D-1 / P-1)

Found by searching `.github/workflows/*.yml` run steps and the scripts they call for the narrative, keyword and article loaders. PLAN re-confirms before choosing.

Correction 07-12-26 (F2/F3): the "Effect" column below describes GitHub's own run. On the PC none of these GitHub outputs arrive (F2), so the decision is per row in the last column.

| Workflow (cron, UTC) | Script / step | Reads | Effect if it cannot see the PC approved choices | Decision (P-1) |
|---|---|---|---|---|
| `narrative-snapshot.yml` (`47 12`) | `python -m api.scripts.snapshot_narrative` | `narrative_config.load_narratives()` and `narratives_for_coin()` on committed `narratives.json` | GitHub's copy misses approved placements and never snapshots `infrastructure` | **Already on the PC** in-process (`narrative_proxies`, F3); GitHub job stays, documented as "does not see approved placements; output not served by the PC" |
| `attention-refresh.yml` (`23 7`), default run | `refresh_attention.py` (includes the Discovery signal snapshot `signal_snapshots.take_snapshot`, which uses `narratives.file_sha()` and memberships) | committed `attention_narratives.json` | GitHub's signal leaves approved coins out | **Required on the PC** (`mysite-attention-refresh`); GitHub duplicate documented |
| `attention-refresh.yml`, ledger/classify/categories steps | `refresh_attention.py` → `narrative_proposals.refresh` | `web_queries.placed_symbols()` | Approved coins look unplaced on GitHub | **Required on the PC**; produces the ledger FR-1 reads |
| `attention-refresh.yml`, `--sources trends` | `refresh_attention.py` → `trends_keywords.safe_load_merged()` | owner keywords + overlays | Approved Trends names not fetched on GitHub | **Required on the PC** (`--with pytrends==4.9.2`) |
| `attention-refresh.yml`, onboarding `classify,resolve_wiki,resolve_trends` | `refresh_attention.py` → `merge_wiki`, `safe_load_merged`, ledger | owner files + overlays; produces the ledger | Resolver on GitHub may re-propose approved coins | **Required on the PC** |
| `attention-refresh.yml`, `record_probe.py` | probe recorder | n/a | n/a | **Never on the PC** (writes tracked `api/data/attention/probe_records.json`) |
| `attention-refresh.yml`, `--sources reddit` | `refresh_attention.py` | queries (`attention_queries.json` + overlay) | Approved query entries missing on GitHub | **Stays on GitHub**, documented (subreddit is information only) |
| `pairs-refresh-snapshot.yml` (`17 11`) | `refresh_cache`, `compute_pairs` | no narrative/keyword/article loader found | none found | No |
| `chain-growth-snapshot.yml`, `liqtide-snapshot.yml`, `liquidity-backfill-snapshot.yml` | `snapshot_chain_growth`, `snapshot_liqtide.py`, `backfill_primaries` | none found | none | No |

Not scheduled on GitHub but reading `narratives.json`: `api/scripts/backfill_pytrends_history.py` (owner-run). If it runs on the PC through `narrative_config`, it sees the approved choices once the loader merges them.

### B2. Functional requirements (numbered)

- **FR-1 Eligibility.** Each run selects coins whose ledger state is `member`, whose resolved class is `normal`, which are not placed (owner file or approved-choices file), and which have no proposal in a blocking state (`proposed`, `held`, `sent`, `picking`, `approved`, `rejected`, `applied`, `needs_naming`). An `expired` coin may be selected once more, then is blocked like `rejected`. Order: oldest membership first, which includes members that were already unplaced when the feature starts. Cap: `max_coins_per_day` (default 3). Nothing runs when the switch is `off` or when no narrative has an approved definition.
- **FR-2 Settings.** A new owner settings document holds:
  - feature switch `mode`: `off` | `shadow` | `live` (independent of `coin_onboarding.json`)
  - provider list in order, each with name, base URL and model id
  - per-day coin cap (3), per-coin call cap (2), daily call budget (20) shared by all proposal kinds
  - expiry days (7), Trends hold days (7), confidence policy (`send-flagged`), quiet-hours delivery time (08:00 Brussels), definition redraft limit (2)
  - the narrative correspondence table (D-2, D-7): `ai-data-compute→ai`, `real-world-assets→rwa`, `layer-2→l2s`, `memecoins→memecoins`, `infrastructure→infrastructure`; each pair must name ids that exist in the respective owner file

  It is validated like `onboarding_settings.validate`: unknown keys refused, ranges enforced. A bad file means the feature behaves as `off` with an alert, never defaults that silently run.
- **FR-3 Model availability check.** Before any call, confirm for each provider that the configured model id is offered and not withdrawn. On Cloudflare, a 410 or error code 5028 (deprecated), from the check or from a call, counts as "model withdrawn". Calls stay free by staying inside the free-plan quota: a daily neuron estimate guard, using each model's rates from settings, stays well under 10,000 neurons/day. On the free plan an over-limit request fails, and that counts as a provider failure. An unusable provider is skipped and the owner is alerted. If none are usable: alert and stop.
- **FR-4 Evidence pack (coin).** It is built only from:
  - CoinGecko description (stripped of HTML, capped) and categories
  - the Wikipedia summary extract
  - ids + names + approved definitions of the narratives that have an approved definition
  - the `narrative_proposals.build` hint for the coin
  - the ledger class
  - the existing Trends candidate list for the coin

  It is stored with the proposal and hashed. It must contain no secrets, paths, chat ids or other coins' private state.
- **FR-5 Model call.** OpenAI-compatible chat call with a fixed versioned prompt per proposal kind, a JSON-only answer schema, temperature 0 (or the provider minimum), a timeout and no tools. At most one retry, on a schema failure. Provider errors (429, 5xx, timeout, refusal) move to the next provider. Every call counts against the daily budget, persisted across restarts.
- **FR-6 Deterministic validation.** Apply rules V1–V15 (B4). The validated proposal is the only thing sent; the raw answer is kept for audit only.
- **FR-7 Proposal store.** One record per proposal (B3.2), with a `kind` (`coin` | `definition` | `narrative-keyword`) and states `proposed → (invalid | held → needs_naming | sent) → (picking →) (approved | rejected | expired) → (applied | recorded_shadow | failed)`; `picking` is transient and coin-only (FR-11), and `held` can also be entered from `picking` with a stored owner pick. Every record has an append-only state history. Atomic writes, with a size cap and sanitising as in `onboarding_store`.
- **FR-8 Telegram send.** One message per proposal in the format of B3.3, with an inline keyboard. Sending goes through the Telegram module only (invariant 5). A message created during quiet hours (23:00–07:00 Brussels) is queued and delivered at 08:00; expiry counts from delivery. Store the `message_id`.
- **FR-9 Telegram receive.** Outbound long polling of updates from inside the Telegram module, with a persisted update offset. A single-instance lock prevents two pollers. Handle only callback queries and reply messages whose chat id **and** sender user id are allowlisted. Answer every callback query. Ignore and count everything else, logging without content.
- **FR-10 Idempotency.** A decision is accepted only from state `sent` (Approve, Reject) or `picking` (picker buttons). Each one is keyed by the proposal id and a nonce carried in the button data. A new nonce is issued whenever the keyboard changes step: picker opened, primary step, reason step, or Back. Toggle and page taps keep the step's nonce, and the selection lives in the store. A tap whose nonce is not the current one is answered "this keyboard changed, use the latest message" and changes nothing. Duplicate updates and second taps on a final button are no-ops with a "no longer open" answer. Confirm moves `picking → approved` (or `held`) in one atomic store write before any apply. Apply is keyed by proposal id, and a second attempt finds `applied` and does nothing.
- **FR-11 Reject narrative picker (coin proposals, D-8).** Reject on a `sent` coin proposal moves it to `picking` and edits the same message (no new message):
  - **Offered list:** every Discovery narrative id with an approved definition, in owner-file order. It is frozen into the record when the picker opens and each button refers to it by index. Nothing is pre-ticked. The header names the bot's rejected primary/secondaries for reference.
  - **Toggle:** a tap ticks/unticks a narrative (label prefixed `✅` when ticked) and persists the ticked set in ticking order. Ticking more than the V3 cap (1 primary + 2 secondaries, or primary only if P-4 forbids secondaries) is refused with an alert.
  - **Pages:** at most `picker_page_size` narrative buttons per page (setting, default 8), with Prev/Next and "page x/y". Confirm, Back and Reject without placing are on every page.
  - **Confirm:**
    - nothing ticked: `answerCallbackQuery` with `show_alert` "Pick at least one narrative"; no state change.
    - exactly one ticked: that narrative is the primary.
    - more than one ticked: the message shows the primary step. The ticked narratives appear as buttons with the first ticked marked primary; a tap moves the mark. Confirm finishes and Back returns to the list with the selection kept.
  - **On final Confirm:**
    - re-run V3 and V12 on the owner's narratives.
    - keep the coin-level fields (Trends name, Wikipedia title, class) exactly as validated for the proposal, re-running V6/V7 uniqueness.
    - record `decision.action = "pick"` with the bot's rejected choice and reason code `wrong-narrative`.
    - if the Trends name is still confirmed: `approved`, then FR-13/FR-14.
    - if it is not: `held` with the pick stored; a later run moves it to `approved` once confirmed, or to `needs_naming` 7 days after the hold began.
  - **Back** (list step): back to the proposal view with Approve/Reject, state `sent`, selection discarded.
  - **Reject without placing:** the reason step (FR-12), then `rejected`.
  - **Expiry:** the picker expires with the proposal (`expires_at` unchanged by picking).
  - **Telegram checks:** the allowlist (FR-9) applies to every picker tap. No model call, no free text.
- **FR-12 Reject reasons.** "Reject without placing" (coin) and Reject (definition/keyword) take a fixed reason code (coin: wrong narrative / wrong Trends name / wrong class / not a real project / other; definition and keyword: wrong meaning / too vague / other) plus an optional typed reply (sanitised, capped), and store it. A rejected coin is blocked from automatic re-proposal; the owner can re-queue it (FR-19). An owner pick records reason `wrong-narrative` without a reason step.
- **FR-13 Apply (no LLM, no git).** On approve with `mode == live`:
  - re-validate against the current owner files and approved-choices files (V13)
  - write the approved choices to the PC-local approved-choices files (B3.4), never to the owner repo files:
    - Discovery placement `{symbol, narrative_id, primary:true}`, plus `primary:false` secondaries if allowed (P-4)
    - history placement for the matched history narrative per the correspondence table
    - Trends name, Wikipedia title, and a query entry if one is missing
    - each with provenance `"owner-approved via Telegram <date>, proposal <id>"`, or `"owner-picked via Telegram <date>, proposal <id>"` for an FR-11 owner pick (same files, same mapping, same rules)
  - make no git, subprocess or network call during apply

  All writes go through the atomic helpers as one all-or-nothing unit: on any failure, restore the before-images and verify by hash. Record before/after hashes per file.
- **FR-14 Shadow.** In `shadow`, approving a `coin` or `narrative-keyword` proposal, or confirming an owner pick, computes the same diff, stores it in the record as `would_apply`, and writes no approved-choices file. Approving a `definition` proposal stores the definition in both `shadow` and `live`, because definitions feed only the model prompt and change nothing on the site. In `off`, nothing runs and taps (picker taps included) are answered "feature is off".
- **FR-15 Alerts.** These go to Telegram through the existing notifier:
  - both providers down
  - model unavailable
  - budget exhausted
  - apply failed
  - settings file invalid
  - approved-choices file invalid (the loaders ignore it and keep last-known-good; owner files still load)
  - poller conflict (another consumer)
  - repeated validation failure for the same coin
  - needs naming (Trends unconfirmed after 7 days; no Approve button)
  - definition rejected after the redraft limit
- **FR-16 Audit.** Every state change is appended to the record history and to the onboarding daily log (`onboarding_store.append_log`), with time (UTC), actor (`system` or `owner`), reason code, provider, model, prompt version and evidence hash.
- **FR-17 Secrets.** A new `deploy/set-<provider>-key.ps1` per provider (or one script for both), mirroring `set-telegram-key.ps1` (DPAPI, `-Status`, `-Remove`), plus a matching loader in `deploy/_common.ps1`. Env var names are added to `telegram_notifier.SECRET_ENV_VARS` so `redact_secrets` covers them. Only key names go in `.env.example`. HTTP clients run with redirects off and with httpx INFO logs suppressed.
- **FR-18 Owner precedence.** Precedence is owner repo files (`attention_narratives.json` entries, `narratives.json`, `trends_keywords.json`, `wiki_articles.json`, `attention_queries.json`) > PC approved-choices files > GitHub resolver `*_auto.json` overlays. Any part already decided by the owner is dropped from the proposal and never written. An approved choice that later conflicts with an owner entry is ignored by the loaders, with a logged reason.
- **FR-19 Operator commands (Telegram replies from the allowlisted owner):**
  - `status`: queue counts per kind, budget used, switch state
  - `requeue <SYMBOL>` (coin) and `requeue def:<narrative-id>` (definition)
  - `pause` / `resume`

  These are read-only except for requeue/pause/resume. None of them writes a site setting.
- **FR-20 Definitions (D-3).** For every Discovery narrative without an approved definition and without an open definition proposal, the run drafts one definition. The evidence pack is the narrative id and name plus the CoinGecko descriptions and categories of up to 5 of its current owner-file members. The answer is a single line of at most 200 characters with at least one verbatim evidence quote (V14). Definition calls count against the shared daily budget; when the budget would be exceeded, the rest wait for the next day. On reject: redraft on a later run with the reason code and note in the prompt, at most 2 redrafts, then alert (FR-15) and exclude until `requeue def:<id>`. Approved definitions are stored in a PC-local definitions file (B3.4) and are never rendered on the site.
- **FR-21 Narrative keywords (D-7).** For every enabled-or-pending history narrative with no keyword in the owner file and none approved, the run drafts 1–2 Google Trends search words (`narrative-keyword` kind). The evidence pack is the narrative label, its approved definition (required first) and the Trends candidates. V15 validates them. The message states that the first approved word becomes the permanent history key. In `live`, approval writes the keyword(s) to the history approved-choices file, and the loader then treats the narrative as live.
- **FR-22 Runtime overlays and loaders (D-1).**
  - `narratives.load_narratives`, `web_queries.placed_symbols`, `narrative_config.load_all_narratives`, `trends_keywords.load_merged`, `onboarding_resolver.merge_wiki` (or the callers that assemble the merged maps) and `web_queries.load_merged` merge the approved-choices files under FR-18 precedence.
  - Changes to either file are picked up on the next request (mtime or hash keyed). `narratives.file_sha()` covers the owner file and the Discovery approved-choices file.
  - An invalid approved-choices file is ignored (last-known-good kept, alert raised) and never breaks the owner-file view.
  - Entries that name a narrative id no longer in the owner file are dropped with a log line.
  - The approved-choices location meets AC-24 (P-2).
- **FR-23 Narratives in both lists (D-7).**
  - `real-world-assets` (Discovery) and `rwa` (history) remain and stay mapped.
  - `infrastructure` is added to `narratives.json` with label "Infrastructure" and coins seeded from the Discovery `infrastructure` members (`LINK, QNT, FIL, ZRO`). It is not live on /narrative (not returned by `load_narratives`, not snapshotted) until it has at least one approved keyword (P-3). Once a keyword is approved it is live with no manual step.
  - Both narratives need approved definitions like every other.
  - On Discovery, `infrastructure` stays subject to `memberships(..., min_coins, ...)`.
- **FR-24 GitHub-hosted consumers (D-1).** Every job marked overlay-dependent in B1a is handled per P-1: registered as a PC scheduled task that reads the merged view, or listed in `deploy/README.md` under "does not see approved placements" with its effect. Nothing in this feature commits, pushes or opens pull requests.

### B3. Data shapes (requirement-level; final names in PLAN)

**B3.1 Model answer (validated coin proposal)**

```json
{
  "schema": "llm-narrative-proposal-v1",
  "symbol": "SUI",
  "coingecko_id": "sui",
  "primary_narrative": {"id": "layer-1", "evidence": [{"source": "coingecko", "quote": "Sui is a Layer 1 blockchain ..."}]},
  "secondary_narratives": [{"id": "defi", "evidence": [{"source": "wikipedia", "quote": "..."}]}],
  "coin_class": {"value": "normal", "evidence": [{"source": "coingecko", "quote": "..."}]},
  "google_trends": {"kind": "term", "value": "sui crypto", "ambiguous_name": true, "qualifier_reason": "SUI is a common word"},
  "wikipedia_title": "Sui (blockchain)",
  "subreddit": "sui",
  "confidence": "high",
  "new_narrative_suggestion": null
}
```

Additional rules for this shape:
- Secondaries: 0–2.
- `confidence` is one of `low`, `medium`, `high`; numeric scores are not used. `low` is sent with a flag.
- `source` is one of `coingecko`, `wikipedia`, `hint`.
- `new_narrative_suggestion` is `null` or `{name, definition, evidence[]}`.

**B3.1b Model answers for the other kinds**

```json
{"schema": "llm-narrative-definition-v1", "narrative_id": "infrastructure",
 "definition": "Networks and services other blockchains rely on, such as oracles, storage and interoperability.",
 "evidence": [{"source": "coingecko", "symbol": "LINK", "quote": "..."}]}
```

```json
{"schema": "llm-narrative-keyword-v1", "history_narrative_id": "infrastructure",
 "keywords": [{"kind": "term", "value": "crypto infrastructure"}]}
```

**B3.2 Store record**

```json
{
  "id": "7f3c2a1b9e",
  "kind": "coin",
  "symbol": "SUI", "coingecko_id": "sui",
  "state": "sent",
  "history": [{"state": "proposed", "at": "2026-12-07T08:01:02Z", "actor": "system", "reason": "eligible"},
              {"state": "sent", "at": "2026-12-07T08:01:09Z", "actor": "system", "reason": "validated"}],
  "mode_at_send": "shadow",
  "provider": "cloudflare", "model": "@cf/qwen/qwen3.8-27b", "prompt_version": "v1",
  "evidence_pack": {"...": "stored copy"}, "evidence_sha256": "...",
  "raw_answer_sha256": "...",
  "proposal": {"...": "B3.1"},
  "validation": {"passed": ["V1", "V3"], "flags": ["class-agrees", "hint-agrees"], "dropped_parts": [], "trends_verdict": "use-term"},
  "telegram": {"message_id": 1234, "nonce": "a91c", "deliver_after": null},
  "decision": {"action": "approve", "at": "...", "reason_code": null, "reason_text": null,
               "rejected_choice": null, "picked": null},
  "picking": null,
  "apply": {"at": "...", "result": "applied", "files": [{"name": "<approved-choices file>", "before_sha256": "...", "after_sha256": "..."}], "would_apply": null},
  "expires_at": "2026-12-14T08:01:09Z"
}
```

`mode_at_send` takes the feature switch value (`shadow` | `live`). Definition and keyword records carry `narrative_id` / `history_narrative_id` instead of `symbol`, plus `redraft_count`. The record stores no chat id, user id, token or key. The allowlist lives in configuration and secrets only.

**B3.3 Telegram message** (plain text, no AI text outside the quoted evidence)

```
Narrative proposal 7f3c2a1b9e  [SHADOW]
Coin: SUI (sui), universe member since 2026-12-05
Primary: Layer 1 (layer-1)
Secondary: DeFi (defi)
Class: normal (matches site class)
Google Trends: term "sui crypto" (common word, qualified per T160), check: use-term
Wikipedia: Sui (blockchain), check: ok
Subreddit: r/sui (info only, not applied)
Confidence: high | Rule-based hint: agrees (category "Layer 1 (L1)")
/narrative history: not tracked (layer-1 has no history narrative)
Evidence:
- layer-1: "Sui is a Layer 1 blockchain ..." [CoinGecko]
- defi: "..." [Wikipedia]
New narrative idea (never applied): none
Model: qwen3.8-27b (Cloudflare Workers AI) | expires 2026-12-14
[Approve] [Reject...]
```

Definition message: `Definition for Infrastructure (infrastructure)`, the one-line draft, its evidence quotes, model, expiry, `[Approve] [Reject...]`. Keyword message: `Trends search words for /narrative Infrastructure`, the words with their check results, the line "the first approved word becomes the permanent history key", `[Approve] [Reject...]`.

**Picker (after Reject on a coin proposal; same message edited)**

```
Pick narratives for SUI (proposal 7f3c2a1b9e)  [SHADOW]
Bot suggested (rejected): Layer 1 + DeFi
Ticked: 2 | page 1/2
[✅ Layer 1] [Layer 2]
[✅ DeFi] [Memecoins]
[AI & data/compute] [Real-world assets]
[Privacy] [Payments & settlement]
[◀ Prev] [Next ▶]
[Confirm (2)] [Back] [Reject without placing]
```

Primary step (more than one ticked):

```
Which is the primary narrative for SUI?
[✅ Layer 1 (primary)] [DeFi]
[Confirm] [Back]
```

After Confirm the message shows the outcome (for example "Owner pick applied: Layer 1 (primary), DeFi", or "recorded (SHADOW)", "held: Trends name not confirmed", "failed: <reason>") and the buttons are removed.

Button data follows `nl:<action>:<proposal id>:<nonce>[:<arg>]` and must stay at 64 bytes or less on every page and step. Actions:
- proposal view: `a` approve, `r` reject (opens the picker or, for definition/keyword, the reason step)
- picker: `t:<idx>` toggle by index into the frozen offered list (never the narrative id, so length is bounded), `pg:<n>` page, `c` confirm, `b` back, `rx` reject without placing
- primary step: `pp:<idx>` choose primary, `pc` confirm
- reason step: `rr:<code>` with a short fixed reason code

Example: `nl:pp:7f3c2a1b9e:a91c:10` is 24 bytes. Long evidence is trimmed so the whole message stays at 4,096 characters or less, with the full evidence kept in the store. After a decision, the message is edited to show the outcome and the buttons are removed.

**B3.4 PC-local approved-choices files** (one logical set; PLAN picks names and location per P-2)

- Discovery placements: `{schema, entries: [{symbol, narrative_id, primary, provenance}]}`
- History placements and keywords: `{schema, coins: {history_id: [SYMBOL]}, keywords: {history_id: [keyword]}, provenance: {...}}`
- Approved Trends names, Wikipedia titles and query entries: the same shape as the matching `*_auto.json` overlay, in separate PC-owned files
- Definitions: `{schema, definitions: {narrative_id: {text, proposal_id, approved_at}}}`

None of these may contain quotes, reasoning or confidence text (AC-18).

### B4. Validation rules (deterministic, after the model)

- **V1 Schema.** Strict JSON matching B3.1/B3.1b. Unknown fields and wrong types are refused. Length caps: quotes 300 characters, names 60, definitions 200.
- **V2 Identity.** `symbol` and `coingecko_id` (or `narrative_id` / `history_narrative_id`) must equal the requested item.
- **V3 Narratives.** Every id must be in the current merged Discovery narrative ids **and** have an approved definition. The primary must not also be a secondary. No duplicates, at most 2 secondaries.
- **V4 Evidence.** Each chosen narrative and the class need at least one quote. Each quote must be found verbatim, after whitespace/case normalisation, in the named source within the stored evidence pack, and be at least 20 characters. One failing quote invalidates that choice. A primary without valid evidence invalidates the proposal.
- **V5 Class.** The value must be in `onboarding_settings.CLASSES`. Compare it with the ledger/`coin_class.resolve` class: disagreement is flagged, and a site class that is not `normal` ends the proposal before any model call (FR-1).
- **V6 Google Trends.**
  - The value must pass `trends_keywords.is_valid_term` / `is_valid_topic`.
  - If the symbol is in `_ambiguous`, the name is shorter than 5 letters, or the name is a common word, the term must contain a word from `trends_candidates.QUALIFIERS` (T160).
  - The term or topic must not be used by another symbol in the owner file, the approved-choices file or the resolver overlay.
  - The `trends_select` verdict for this coin and term must be `use-term`/`use-topic`. Otherwise the proposal is `held` for up to 7 days, then `needs_naming` (D-6).
- **V7 Wikipedia.** The title must pass the same rules as `onboarding_resolver.wiki_verdict`: page exists with no redirect mismatch, not a disambiguation page, name or symbol in the first sentence, crypto terms present, title not assigned to another symbol. If it fails, the part is dropped and flagged.
- **V8 Subreddit.** Must match `web_queries.SUBREDDIT_RE`. Information only.
- **V9 New-narrative suggestion.** Length-capped and sanitised. Stored and displayed only.
- **V10 Text safety.** All strings pass `onboarding_store.sanitize` rules (no control or bidi characters), and the HTML/markup in the message is escaped.
- **V11 Hint cross-check.** Disagreement with the `narrative_proposals` hint is flagged, not blocking.
- **V12 Owner precedence.** Drop every part the owner already decided (FR-18). If the coin is already placed (owner file or approved-choices file), the proposal is void.
- **V13 Apply-time re-check.** Repeat V3, V6 (uniqueness), V7 (uniqueness), V12, V15 (uniqueness) and the `onboarding_approve.py` preconditions against the owner files and approved-choices files as they are now. Any failure means `failed` plus an alert, and nothing is written.
- **V14 Definition.** One line (no newline), 20–200 characters, sanitised, at least one quote verbatim in the definition evidence pack. It must not name a coin ticker as the definition itself.
- **V15 Narrative keyword.** 1–2 values, each passing `is_valid_term`/`is_valid_topic`, not equal to any keyword of another history narrative (owner or approved), and not already in the owner entry. If the owner entry already has keywords, the proposal is void.

### B5. Failure modes

| Failure | Behaviour |
|---|---|
| Main provider 429/5xx/timeout | Next provider; record which one answered |
| All providers down / budget exhausted | Telegram alert; no proposal; item retried next run |
| Configured model missing or no longer free | Alert; feature paused until the settings change |
| Model answer invalid after 1 retry | `invalid`; reason logged; alert if the same coin fails on 3 runs |
| Prompt injection in description/Wikipedia text | Output is constrained to existing ids with approved definitions and verified quotes; no tools; nothing executed; worst case is a proposal the owner rejects |
| Trends name unconfirmed | `held` up to 7 days, then `needs_naming` alert without Approve; Trends part never applied unconfirmed |
| No approved definitions yet | No coin proposals; definition proposals run first |
| Definition rejected 3 times | Alert; narrative excluded until `requeue def:<id>` |
| Telegram send fails | Stay `proposed`; retry next run; no duplicate (keyed by id) |
| Telegram poll conflict (another consumer, HTTP 409) | Alert once; poller backs off; no decisions lost (the offset is not advanced) |
| Duplicate/late callback | No-op with a "no longer open" answer |
| Tap while switch is `off` | Answer "feature is off"; no state change |
| Confirm in the picker with nothing ticked | Alert "Pick at least one narrative"; no state change |
| Stale picker keyboard (older step nonce) | "This keyboard changed, use the latest message"; no state change |
| Picker open at expiry | `expired`; message edited; later taps "no longer open" |
| Trends name no longer confirmed at picker Confirm | `held` with the owner pick; applied when confirmed; `needs_naming` after 7 days |
| Picked narrative lost its definition or was removed before Confirm | V3 refuses; alert in the callback answer; picker re-shown without it |
| Owner edits files between send and approve | V13 refuses; `failed` + alert |
| Write fails part-way | All-or-nothing restore; `failed` + alert; files byte-identical to before |
| Approved-choices file corrupt or invalid | Loaders ignore it, keep last-known-good, alert; owner files still load; site never breaks |
| Repo update on the PC | Approved-choices files untouched (AC-24) |
| GitHub-hosted job reads committed files without the PC's approved choices | Per P-1: job moved to the PC scheduler, or documented divergence (B1a, AC-25) |
| Settings file invalid | Feature behaves as `off` + alert |
| Restart mid-flow | Resume from the stored state; never re-send a `sent` proposal |

### B6. Security and legal

- **Data sent to providers:** public text only (CoinGecko description and categories, Wikipedia extract, narrative names and approved definitions, rule hint). No keys, chat ids, paths or personal data (AC-2). Cloudflare Workers AI does not train on inputs. OpenRouter is no longer used (owner decision 07-12-26).
- **Commercial use:** **Owner decision D-5:** the site is personal and non-commercial. Cloudflare Workers AI free plan: production use allowed (owner-verified 07-12-26). gpt-oss-120b is Apache-2.0 [qwen3.8-27b licence not verified in this SPEC; PLAN Phase 0 records it]. Wikipedia text is CC BY-SA and CoinGecko descriptions fall under CoinGecko's terms. Both are used only internally (model prompt and Telegram) and are never republished on the site (AC-18).
- **Secrets:** see FR-17. The Telegram token, chat id and allowlisted user id never go to the model or into the store.
- **Telegram trust:** allowlist on chat id **and** sender user id, a nonce per message, and only button data whose prefix is known. Every incoming text is treated as untrusted. No command can write a site setting except Approve on a valid `sent` proposal.
- **Repository safety:** the feature never runs git and never writes owner repo files (AC-10, AC-19). Approved choices stay on the PC.
- **Supply chain:** use the existing HTTP library already used by the Telegram module and onboarding. A new SDK dependency is an INNOVATE decision, not assumed here.

### B7. Test grounding (existing surfaces the scenarios extend)

- **Ledger, class, hint:** `api/tests/data/attention/test_coin_ledger.py`, `test_coin_class.py`, `test_narrative_proposals.py`.
- **Trends, Wikipedia, overlays:** `test_trends_keywords.py`, `test_trends_candidates.py`, `test_trends_select.py`, `test_onboarding_resolver.py`, `test_onboarding_overlay.py`, `test_onboarding_store.py`, `test_onboarding_settings.py`, `test_onboarding_sources.py` (all under `api/tests/data/attention/`).
- **Narrative loaders:** `api/tests/analytics/attention/test_narratives.py` (asserts placed coins have query entries; extended to the merged view), `api/tests/analytics/attention/test_onboarding.py`, `api/tests/analytics/narrative/test_narrative_config.py` (extended for the approved-choices merge and the pending `infrastructure` entry).
- **Owner tools:** `api/tests/scripts/test_onboarding_approve.py`, `test_onboarding_reverse.py`.
- **Telegram:** `api/tests/data/test_telegram_notifier.py`. The env is cleared by the autouse `_clear_telegram_env` in `api/tests/conftest.py`.
- **Isolation:** `api/tests/conftest.py::isolated_cache` and `api/tests/network_guard.py::deny_network` (AC-19).
- **Invariant guards:** `api/tests/tooling_guards/test_freshness_coverage_guards.py` (Telegram address isolation, atomic-write boundaries). It is extended so provider HTTP calls live in one module, the feature has no git/subprocess use, the overlay location stays outside committed paths (AC-24), and the consumer inventory holds (AC-25).
- **Deploy shape:** `api/tests/deploy/test_deploy_config_shape.py` (pattern for the new key script and any new PC scheduled task).
- **Browser:** `web/e2e/narrative.spec.ts` against a seeded copy (AC-10 Hybrid). CI does not run Playwright; the gate owner runs it.
- **Network tests:** the opt-in `integration` marker exists for real-provider tests, but this feature adds **none**, because live provider calls from tests are forbidden.

### B8. Owner intent (verbatim-derived, from Main)

"Coin enters universe trial → existing filter system → 14 days in top 100 → an LLM determines which narrative(s) the coin fits, which Google Trends names to use, plus extra useful fields → proposal sent to owner's existing Telegram bot → owner approves/rejects in Telegram → if approved, the system applies it automatically and the site renders it with NO LLM involved after the proposal. The LLM must be FREE (no credit card) and used legally; Google/Gemini is ruled out. Quality must not degrade: no false reasoning reaches the site."

Owner answers of 07-12-26 (relayed by Main): no PR per approval, "should go smooth without too much manual handling"; mapping accepted; AI-drafted, owner-approved definitions; own off/shadow/live switch; privacy acceptable, site personal and non-commercial; all other defaults accepted; "real-world-assets" (RWA) and "infrastructure" must exist in both narrative lists.

### B9. Follow-up risks (recorded, not in scope)

- Two narrative lists with different ids (4, now 5, vs 11) will keep drifting until they are merged. This feature only syncs the mapped subset (D-2, D-7).
- Approved choices exist only on the PC. If the PC's data root is lost, they are lost too; the store and audit log are on the same root. Backup is outside this feature.
- If P-1 keeps any overlay-dependent job on GitHub, its outputs (nightly /narrative snapshot, Discovery signal snapshot) diverge from what the PC shows for approved coins, by design and documented.
- The free model roster and limits can change at any time. The availability check makes this visible but cannot prevent a pause.
- `pytrends` is unofficial and archived upstream (2025-04). Trends verification (V6) depends on it, so proposals may be held more often when Trends is capped.
- The market-data detail fetch must start keeping the coin description (FR-4). Its live response shape is marked UNVERIFIED in code until probe P-O0.

### B10. Change log of this SPEC

- 07-12-26: first draft, `SPEC_INTENT_BLOCKED` on OQ-1–OQ-13.
- 07-12-26: owner answers applied:
  - D-1: PC-local overlays, no git, Actions consumers inventoried and handed to PLAN as P-1
  - D-2 and D-7: mapping, with `infrastructure→infrastructure` added
  - D-3: definitions as a new `definition` kind
  - D-4: own off/shadow/live switch
  - D-5: privacy and non-commercial use recorded
  - D-6: remaining defaults
  - D-7: RWA/Infrastructure in both lists, and the `narrative-keyword` kind
  - Added AC-21 to AC-26, FR-20 to FR-24, V14/V15, B1a and B3.4
  - Status set to ready for INNOVATE/PLAN.
- 07-12-26: owner change request D-8 (relayed by Main):
  - Reject on a coin proposal opens a multi-select narrative picker, replacing "change primary/secondary"
  - New transient state `picking`
  - FR-1, FR-7, FR-10, FR-11, FR-12, FR-13, FR-14 updated
  - B3.2 record and the B3.3 picker message and button scheme updated
  - Added AC-27 to AC-31 and US-13; AC-7 and AC-12 adjusted; failure-mode rows added
- 07-12-26: corrections after INNOVATE (F2/F3) and owner decisions relayed by Main at PLAN:
  - B1 "Where existing overlays live" corrected: GitHub-committed attention data and `*_auto.json` overlays never reach the PC cache root (F2); the /narrative snapshot already runs in-process on the PC (F3)
  - B1a gains a per-row P-1 decision; P-1 makes the PC attention refresh a requirement; `record_probe.py` never runs on the PC; no `.github/` change
  - `pytrends==4.9.2` added to the api environment (owner decision)
  - Provider order: superseded by the next entry
- 07-12-26: owner-verified provider change (relayed by Main):
  - Main provider: Cloudflare Workers AI `@cf/openai/gpt-oss-120b` with strict `json_schema` (free Workers plan, 10,000 neurons/day, production allowed, no training). Fallback: Cloudflare `@cf/nvidia/nemotron-3-120b-a12b` after it passes the availability probe, otherwise Groq once the owner has it working.
  - OpenRouter removed entirely; no per-provider mode restriction. `shadow` is a rollout step only.
  - Owner probe 2026-12-07: gpt-oss-120b plain and strict `json_schema` both valid (3.9 s, 2.6 s). `@cf/moonshotai/kimi-k2.5` returns 410/5028 (deprecated), so it is excluded and 410/5028 now means "model withdrawn" (FR-3, AC-15).
  - FR-3 and AC-15 reworded: withdrawn-model handling plus a neuron-budget guard, replacing the zero-price check. B3.2/B3.3 examples and B6 updated.
- 07-12-26: owner amendment "pick the model with the highest reasoning" (relayed by Main): main is `@cf/qwen/qwen3.8-27b` (pending owner probe; prompt-JSON fallback if strict schema is unsupported); fallback is `@cf/openai/gpt-oss-120b`; the Nemotron 3 120B fallback is dropped. The neuron guard uses per-model rates (qwen 40,909/M in, 290,909/M out; about 700 neurons per coin call worst case). Rationale and sources are in Constraints.
- 07-12-26: the owner probe PASSED for `@cf/qwen/qwen3.8-27b` (plain and strict `json_schema`; ONDO placed correctly). Qwen is confirmed main with strict `json_schema`. Parse rule: strip surrounding whitespace only.
