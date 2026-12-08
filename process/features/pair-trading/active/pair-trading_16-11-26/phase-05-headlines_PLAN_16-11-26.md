---
name: plan:pair-trading-phase-05-headlines
description: "Pair Trading - Phase 05: headline side lane (publisher and exchange-announcement lanes, rule tagging, dedupe, refresh, missing states, market-wide rows, accuracy evidence)"
date: 16-11-26
metadata:
  node_type: memory
  type: plan
  feature: pair-trading
  phase: phase-05
---

# Phase 05 - Headlines and Exchange Announcements (Side Lane)

**Program:** pair-trading
**Umbrella plan:** process/features/pair-trading/active/pair-trading_16-11-26/pair-trading-umbrella_PLAN_16-11-26.md
**Date**: 16-11-26
**Complexity**: COMPLEX (one phase of a 9-phase program)
**Status**: ⏳ PLANNED
**Phase status:** ⏳ PLANNED
**Report destination:** process/features/pair-trading/active/pair-trading_16-11-26/phase-05-headlines_REPORT_16-11-26.md (flat in the program task folder)
**SPEC (frozen):** process/general-plans/active/pair-trading_16-11-26/pair-trading_SPEC_16-11-26.md
**Contracts:** pair-trading-contracts_REF_16-11-26.md (sections 6, 9, 10, 11.1, 11.3, 11.4, 13, 14). **Ownership:** phase-blast-radius-registry.md (Phase 05 rows)

**TL;DR:** After this phase a headline lane sits beside all three views. It lists recent altcoin headlines from approved publishers and, as a separately named lane, exchange announcements with a neutral event type. Each headline shows the rule that tied it to a coin; anything not caught by a stated rule stays untagged. The same story from several publishers appears once. The lane refreshes every 5 minutes by default and you can change that. An empty list for a coin always says which of three reasons applies. Tagging accuracy is measured on a hand-labelled sample of real headlines that you confirm once. This is a side lane, not a fourth view. Nothing is built until this plan passes validation and you say "ENTER EXECUTE MODE" for Phase 05.

Quick links: [Purpose](#purpose) / [Entry Gate](#entry-gate) / [Checklist](#implementation-checklist) / [Acceptance Criteria](#acceptance-criteria) / [Exit Gate](#exit-gate) / [Verification Evidence](#verification-evidence) / [Handoff](#resume-and-execution-handoff)

---

## Purpose

The trader asked for a detailed altcoin headline feed that updates on its own (US-6) and for negative news to be visible without the site judging it (US-9). This phase delivers SPEC outcomes 17 to 22 and proves AC-10, AC-11 and AC-12. It also collects the market-wide announcement rows that Phase 07 draws on the Timeline (REF 11.3) and exposes the pure reader `announcement_events` that Phase 07 composes (REF 11.4). It comes after the chart phases in the default order because it needs nothing from them; its exchange-host adapters wait for Phase 02 because every call to a venue host goes through the venue budget.

What this phase is not: no sentiment, importance or score (also not one supplied by a source); no full article text; no historical news archive; no timeline drawing (Phase 07); no evidence panel on the Pair view (Phase 07 reuses this phase's components there).

## Overview

Context to load at RESEARCH: `process/context/all-context.md` (router), `architecture.md`, `operating-instructions.md`, `decisions.md` (D-2, D-16, D-32), `data-sources/all-data-sources.md` ("New dataset workflow"), `tests/all-tests.md`; the frozen SPEC (section 4 outcomes 17-22, AC-10..12, AC-19, AC-20, C-12, C-20, Background B7); the contracts REF; the Phase 01 and Phase 02 reports.

Facts this plan rests on (all re-checked at Step 0):

| Fact | Where | Tag |
|---|---|---|
| Item model, tag rule names, three per-coin states, refresh default 300 s, accuracy evidence | REF 11.1 | PROPOSED (contract) |
| Market-wide rows come from announcement items with `scope == "market-wide"`; Phase 05 owns collection, classification rule and tests | REF 11.3 | PROPOSED (contract) |
| `EventRecord` kinds available to announcements: `listing`, `delisting`, `market-wide` | REF 11.4 | PROPOSED (contract) |
| Source gate `sources.permits(source_id, action)` before any client is built; one approval per publisher and per venue | REF 6 | PROPOSED, built by Phase 01 |
| `budget.acquire(host, weight, caller=, timeout_s=)` for every venue-host call | REF 9 | PROPOSED, built by Phase 02 |
| About a dozen keyless publisher feeds and documented announcement endpoints on Bybit, OKX, KuCoin, Bitget, Bithumb answered on 15-11-26; terms were not read; Binance and Upbit only through undocumented site endpoints | SPEC B7 | FROM-RESEARCH |
| On 566 live titles, case-insensitive bare tickers gave false matches ("hype", "stable"); the rule ladder tagged 250; common-word names (Sky, Gram, Near, Stable, Midnight) need supporting context; accuracy not yet measured | SPEC B7 | FROM-RESEARCH |
| `title`, `summary`, `matched_text` are verbatim source text, exempt from word checks and only from word checks | REF 11.1, 13 | PROPOSED (contract) |
| The existing token scan covers `api/` and `web/`; whether it reads JSON fixtures is not known | `api/tests/analytics/test_no_verdict_symbols.py` | EXISTING, scope [INFERENCE] until Step 0.5 |

### Design decisions fixed by this plan (technical defaults, not owner questions)

1. **Two lanes, one store, one endpoint.** `lane` is `publisher` or `exchange-announcement`. The side lane shows them as two separately named lists, never mixed.
2. **Tagging reads the title and the publisher's own tags only.** The summary is shown but not used for tagging, because excerpts add passing mentions. Step 0.7 may revise this only with measured evidence from the development sample.
3. **Rule ladder, first match per coin wins, in this order:** `source-tag`, `bracketed-ticker`, `cashtag`, `full-name`, `case-sensitive-ticker`. The matched rule and the matched text are stored and shown.
4. **Fail closed per coin.** `headline_tag_rules.json` has one explicit row per universe coin with `ordinary_word_ticker` and `ordinary_word_name` set true or false (no default). An ordinary-word ticker never fires `case-sensitive-ticker`; an ordinary-word name never fires `full-name` unless the row lists a supporting phrase (for example the project's two-word form). A coin with no row, or with no rule left that can fire, is `cannot-be-collected`.
5. **Tagging is done at collection time and stored.** The API reads the store only. The store keeps the rules file hash and the per-coin collectable list written by the last collection run, so `cannot-be-collected` is answered without reading the rules file in a request. Changing the rules does not silently re-tag old items: a re-tag is an explicit script mode that records the old and new hash.
6. **Dedupe is a stated rule, not a model.** `id` = hash of the canonical link. `story_id` groups items from different publishers whose normalised titles match under a fixed rule within a fixed time window; the earliest item is shown with `other_source_count`. The rule's parameters are proposed at Step 0 from the development sample, written into `headline_dedupe.py` as named constants, and proven on golden fixtures. Items of the announcement lane are never merged with publisher items.
7. **Round-up** = an item tagged to at least a fixed number of coins (proposal: 4, confirmed at Step 0) or carrying a publisher category listed as a round-up in the rules file. Marked, hideable, never dropped.
8. **Event type comes from the venue's own category field** through a mapping table in the adapter; an unmapped category is `other`. Titles are not parsed to guess an event type. Publisher items have `event_type = None`.
9. **Scope.** An announcement is `market-wide` when it is not tied to one universe coin (REF 11.3): the venue category is a venue-wide one (maintenance, trading halt, network-wide deposit or withdrawal suspension), or it names two or more universe coins in one notice (for example a delisting batch). It is `coin` when exactly one universe coin is tagged. An announcement tagging no universe coin and not venue-wide is stored with `scope = "coin"` and an empty coin list, is shown only in the full announcement list and yields no event record.
10. **`announcement_events(coin_ids, start, end)`** returns exactly one `EventRecord` per qualifying announcement, and its `id` equals that item's `HeadlineItem.id` (REF 11.4, pinned for Phase 07), so no id appears twice: a `listing` or `delisting` record with the coin's id for a `coin`-scope item of that event type, or one `market-wide` record with `coin_id = None` for a `market-wide` item (the coins a batch names are read from the item by that id). `announced_at` = `published_at`; `scheduled_for` is filled only from a structured date field of the venue's documented response, never from title text; `date_precision = "instant"`. Caution notices, suspensions and migrations for a single coin stay in the lane (and later in the evidence panel); the frozen `EventRecord.kind` has no kind for them and none is added.
10a. **`announcement_coverage() -> dict[source_id, LaneCoverage]`** (REF 11.4): per announcement source `first_collected_at`, `last_collected_at`, `state` (a `SourceStatus.state` value) and the collection gaps between them. A gap is a stretch between two successful runs of that source longer than the lane's staleness threshold, read from the store's per-run log. Phase 07 states "no event in range" only inside this covered span.
11. **Refresh.** The lane polls `/headlines` every 300 s by default; the control offers fixed choices (proposal: 60, 120, 300, 600, 900 s) kept in the browser's local storage, not in the shared URL selection (REF 7 is frozen and has no such parameter). The lane shows the time of its last successful update and, separately, the time of the last collection run. Collection itself is a one-shot script run every 5 minutes by the host scheduler; the API never calls a source.
12. **Feed parsing.** Feeds are untrusted XML. A feed body containing a document type or entity declaration is rejected before parsing, bodies are size-capped, and only allow-listed elements are read. Whether a safe parser is already a dependency is checked at Step 0.4; adding one is a stop-and-ask.
13. **Summary** = the feed's own excerpt with markup removed and capped (proposal: 300 characters). Article pages are never fetched.
14. **Retention.** Items are kept from the first collection day (they cannot be fetched again), within each source's approved `retain` scope, under `cache/pair_trading/headlines/` (gitignored). Nothing collected is committed, with one exception that needs the owner's explicit yes: the hand-labelled accuracy sample (see Entry Gate).

### Execution strategy (vc-agent-strategy-compare, Simple Mode, recorded 16-11-26)

| Signal | Present | Evidence |
|---|---|---|
| S1 multi-package (3+) | No | `api/`, `web/`, plus three small files under `deploy/pair-trading/` |
| S2 schema/API surface | Yes | new `/headlines` route, new store, shared `layout.tsx` |
| S3 3+ viable directions | No | lanes, rules and states are fixed in REF 11.1; open points are parameters |
| S4 phase program | Yes | 9 phases |
| S5 depth requested | No | |
| S6 high-risk class | Yes | public API, external-source trust boundary (untrusted XML, about 17 new hosts), a new scheduled task |
| S7 5+ files | Yes | about 45 new files, edits to 5 shared entry files |

Score 4/7 (HIGH).

| Strategy | Agent count | Verdict |
|---|---|---|
| Sequential | 7 (one per loop step) | **Chosen.** Tagging, dedupe, store, analytics, router and lane are one chain over one model file; the accuracy measurement must run against frozen rules; supervision gates sit between steps. |
| Parallel subagents | 1 + 3 (publisher adapters, venue adapters, web) + 1 merge = 5 | Rejected for EXECUTE: all three write against `headlines.py` models and the store, and the venue half is gated on Phase 02 and on separate approvals. Acceptable only for read-only terms reading at RESEARCH (about 17 sources) if the owner allows subagents; default is one agent. |
| Workflow | P7 x A1 x I1 = 7 | Rejected: no workflow runner in this harness; item count known. |
| Agent team | M3 x R1 = 3 | Right by score, unavailable in this harness; no live cross-talk is needed under supervision. |

Recommended: sequential, one agent per loop step, opus only for EXECUTE, sonnet elsewhere; EVL by an independent tester. Cost guard not triggered. The owner confirms this before EXECUTE.

---

## Phase Completion Rules

A phase is NOT complete until:

1. **Integration Test** - Works with other system pieces
2. **Manual Test** - User can perform the action
3. **Data Verification** - Database/state changes confirmed
4. **Error Handling** - Failure cases handled gracefully
5. **User Confirmation** - User says "it works"

Status meanings:
- ⏳ PLANNED - Not started
- 🔨 CODE DONE - Written but not E2E tested
- 🧪 TESTING - Currently being tested
- ✅ VERIFIED - Tested AND confirmed working (user confirmed)
- 🚧 BLOCKED - Has issues

After each phase, document:
- [ ] What was tested manually
- [ ] Data verified in the store (show command + result)
- [ ] Errors encountered and fixed
- [ ] User confirmation received

Real-data rule for this phase: VERIFIED needs real items from at least one approved publisher and at least one approved announcement source flowing on the owner's PC, and the accuracy figures from the real labelled sample. A lane that only reads "source unavailable" or "source not approved" does not count.

---

## Entry Gate

- Freshness rules (added 07-12-26): the plan supplement maps every step to umbrella rules F-1..F-8 (`## Global Constraints` > "Freshness and platform rules for Phases 05-09", RFC-004/005; base `main`). New announcement/headline datasets register a `DatasetSpec` (`observe_only` when the collector writes them); new chart/list containers mount `<ChartStatus />`; storage via `cache.cache_root()` and atomic writes; reasons via `PAIR_TRADING_CLOSED_CODES`. PVL checks this.
- Phase 01 is ✅ VERIFIED (source gate, envelope, section router, seeder runner, `layout.tsx`, no-verdict gate exist). In the default order Phases 02, 03, 04 and 08 are also VERIFIED; this plan needs only 01 for the publisher lane.
- For Step I (exchange-host adapters): Phase 02 is ✅ VERIFIED, and each announcement host has an owner-approved row in `api/data/pair_trading/budget_shares.json` (REF 9, CR-05-1 resolved 17-11-26). A host that already has a row (for example `api.bybit.com`, if Phase 02 collects bars there) is used at its approved share, shared with every other ledger caller, unless the owner approves a changed share. A host without a row (expected: `www.okx.com` and the KuCoin, Bitget and Bithumb announcement hosts) gets one row added by this phase while it holds the file, after Step 0.3 records that host's caller inventory in this phase's report (the P-PT-INV columns) and the owner approves the share. This phase never edits `budget.py`. Steps A-H and J do not wait for any of this.
- This plan's `## Validate Contract` is written by vc-validate-agent (PVL). Today it is a placeholder, so EXECUTE is blocked.
- The owner said "ENTER EXECUTE MODE" for Phase 05.
- Source approvals recorded through the existing workflow, one per source, with scope (`collect`, `retain`, `display`): at least one publisher feed before Step E's live run, at least one announcement source before Step I's live run. Steps A-D, F-H run on fixtures and wait for no approval. Recommendation to the owner: approve at least three publishers, so that cross-publisher dedupe can be observed on real data and not only on fixtures.
- Owner decision needed at entry (one question): may the hand-labelled sample (titles, links, publisher, time, labels; no article text) be committed as a test fixture? Recommendation: yes for sources whose approval covers it, since AC-11 asks for an automated check on the stored sample. If no: the sample stays under the cache root, its SHA-256, date and size go in the report, and the accuracy check is an owner-PC run recorded as Hybrid evidence.
- No venue caller of this phase runs outside the owner's PC; `.github/**` is not touched.
- A work branch from the agreed base; a saved test baseline for that base (pytest, vitest, tsc, island build, the section's existing E2E specs, `pairs.spec.ts`).

---

## Blast Radius

Exact list: `phase-blast-radius-registry.md`, section "Phase 05". Summary:

- New, API: `api/data/pair_trading/headlines_feeds.py`, `announcements_<venue>.py` (one per approved venue only), `headline_store.py`, `headline_tag_rules.json`; `api/analytics/pair_trading/headlines.py`, `headline_tagging.py`, `headline_dedupe.py`; `api/models/pair_trading/headlines.py`; `api/routers/pair_trading/headlines.py`; `api/scripts/pair_trading_collect_headlines.py`, `pair_trading_headline_accuracy.py`, `pair_trading_seed/headlines.py`; `api/tests/pair_trading/test_headline*.py`, `test_announcement*.py`, `fixtures/headlines/**`.
- New, deploy: `deploy/pair-trading/start-pair-headlines.ps1`, `register-headlines-task.ps1`, `README-headlines.md`.
- New, web: `web/components/pair-trading/headlines/**`, `web/lib/api/pair-trading/headlines.ts`, `web/lib/types/pair-trading/headlines.ts`, `web/e2e/pair-trading-headlines.spec.ts`, vitest for these.
- Edited by transfer, own lines only: `api/routers/pair_trading/__init__.py` (one import, one include), `api/scripts/seed_e2e_pair_trading.py` (one explicit call), `api/data/pair_trading/sources.json` (this phase's publisher and announcement rows), `api/tests/pair_trading/no_verdict.py` and `test_no_verdict_contract.py` (this phase's models, seeded requests and the three source-text fields), `web/app/pair-trading/layout.tsx` (mounts the side lane), `api/data/pair_trading/budget_shares.json` (one row per announcement host that has none, Step I).
- Risk tier: RT4 (a new scheduled process on the owner's PC, about 17 new external hosts, untrusted XML, a public API route) plus Playwright. No new dependency unless Step 0.4 raises a stop-and-ask. No change to `web/playwright.config.ts` is planned (no new env name).
- Not touched: everything in the registry's forbidden list; `common.py`, `events.py`, `selection.ts` (frozen); `budget.py` and every other Phase 02 file; the three existing guard tests; the perp lane; `deploy/README.md` and `deploy/register-tasks.ps1`.

---

## Implementation Checklist

Each step ends with its own test gate; fix inside the step before moving on. Names are from the contracts REF; do not rename.

### Step 0 - Pre-phase research (RESEARCH loop step; present findings and STOP)

No data endpoint of an unapproved source is called in this step. Documentation and terms pages are read only.

- [ ] 0.1 Re-read the REF sections above, the Phase 01 and Phase 02 reports and the built `sources.py`, `budget.py`, `layout.tsx`, seeder runner and gate lists; record drift against this plan.
- [ ] 0.2 Publishers: for each candidate feed, record the documented feed address, format (RSS or Atom), fields available (publisher tags or categories, excerpt), terms of use as read (collect, keep, show privately), and any bot check. Output: one table row per publisher with a recommendation to ask for approval or not. A publisher behind a bot check is dropped (D-16).
- [ ] 0.3 Announcement venues (Bybit, OKX, KuCoin, Bitget, Bithumb): documented endpoint, parameters, pagination, category values, structured date fields, documented rate-limit weight, terms. Draft the category-to-`event_type` mapping and the venue-wide category list per venue. Binance and Upbit stay out unless the owner approves an undocumented endpoint explicitly. For each announcement host without a row in `budget_shares.json`: the caller inventory (process, machine, cadence, weight per call, peak weight per minute; the P-PT-INV columns) and a proposed share with the arithmetic, for the owner's approval.
- [ ] 0.4 Check `api/pyproject.toml` (read only) for an XML parser that refuses entity expansion. If none, the adapter uses the standard library behind the reject-before-parse rule (design decision 12); a new dependency is a stop-and-ask.
- [ ] 0.5 Guard scope: read `test_no_verdict_symbols.py` and the two other existing guards and state exactly which file types and folders they scan. Decide where and in what format headline fixtures and the labelled sample live so that verbatim titles cannot trip a guard. Read the perp lane's plan (read-only) for its planned word guard's scan scope and report; no perp file is edited. If verbatim source text cannot coexist with an existing guard, STOP and ask; the text is not altered and the guard is not edited.
- [ ] 0.6 E2E mechanics: confirm the installed Playwright version supports a controllable page clock; decide how a new item is added to the seeded store between two polls (a guarded seed-module command run from the spec against the E2E cache root, by precedent if one exists). Mocking the API response in the browser is not accepted as proof of AC-10.
- [ ] 0.7 Ordinary-word list: for every eligible coin, decide and record whether its ticker and its name are ordinary words, using a word list read offline at research (not shipped) and the known cases in SPEC B7; list the supporting phrases for each. Propose the dedupe parameters and the round-up count from a development sample (see J1).
- [ ] 0.8 Decide the store layout (proposal: one file per UTC month under `cache/pair_trading/headlines/`, written atomically, plus `tagging_state.json` and per-run status files) and the staleness threshold per lane (proposal: 1800 s), declared next to the adapters.
- [ ] 0.9 Record the test baseline. Present findings to the owner, including the approval requests. PAUSE.

### Step A - Models

- [ ] A1. `api/models/pair_trading/headlines.py`: `HeadlineItem` and `HeadlineTag` exactly as REF 11.1 (`title`, `summary`, `matched_text` marked `source_text`); `HeadlineCoinState` (`state`: `no-headlines-in-period` | `cannot-be-collected` | `source-unavailable`, `reason`, `period_start`, `period_end`, `healthy_sources[]`, `unavailable_sources[]`); `HeadlinesResponse` (`items[]`, `coin_state: HeadlineCoinState | None`, `last_collected_at`, `refresh_default_seconds = 300`, `hidden_roundups: int`, `sources`, `generated_at`). No field for sentiment, importance or any score exists.
- [ ] A2. Validators: `event_type` is set only when `lane == "exchange-announcement"`; `scope == "market-wide"` only in that lane; every tag has `rule` in the closed set and non-empty `matched_text`; a response with `coin` given and no items must carry `coin_state`.
- [ ] A3. `test_headline_models.py`: a passing and a failing case per validator. Run it - green.

### Step B - Tag rules and tagging

- [ ] B1. `api/data/pair_trading/headline_tag_rules.json`: `as_of`, `status` (`proposed` | `reviewed`), one row per eligible coin (`coin_id`, `symbol`, `names[]`, `ordinary_word_ticker`, `ordinary_word_name`, `supporting_phrases[]`, `source_tags{publisher_id: [tag strings]}`), `roundup_categories`, `roundup_min_coins`. Content from Step 0.7; the owner reviews it with the labelled sample (Step J).
- [ ] B2. `api/analytics/pair_trading/headline_tagging.py`: `load_rules(path=None)`, `tag(title, source_tags, rules) -> list[HeadlineTag]`, `collectable(rules, universe) -> dict[coin_id, bool]`. Pure functions; the rules are a parameter, so tests and the seeder pass fixture rules without any environment override.
- [ ] B3. `test_headline_tagging.py`, fixture titles for: each of the five rules firing; a bracketed ticker; an ordinary word that is also a coin name with no supporting rule (stays untagged); the same word with a supporting phrase (tagged by `full-name`, phrase recorded); a lower-case ticker inside a word (no tag); two coins in one title; a coin with no rules row (never tagged, `collectable` false); a rules file missing an `ordinary_word_*` value fails loudly with the coin named.
- [ ] B4. Run the touched test file - green.

### Step C - Dedupe and round-ups

- [ ] C1. `api/analytics/pair_trading/headline_dedupe.py`: `canonical_link(url)`, `item_id(url)`, `assign_stories(items) -> items with story_id and other_source_count`, `is_roundup(tags, categories, rules)`. Parameters are named constants with the Step 0.7 values.
- [ ] C2. `test_headline_dedupe.py`: three publishers, one story, shown once with the earliest `published_at` and `other_source_count == 2`; two different stories about the same coin stay apart; the same link with tracking parameters is one item; an announcement and a publisher item about the same listing are not merged; a round-up of N coins is marked and `hide_roundups` removes it and reports `hidden_roundups`.
- [ ] C3. Run the touched test file - green.

### Step D - Store

- [ ] D1. `api/data/pair_trading/headline_store.py`: `append(items)` (idempotent on `id`; `first_seen_at` is never changed by a later run), `read(since, until, lane=None, coin_id=None)`, `get(item_id)`, `write_tagging_state(rules_hash, collectable)`, `read_tagging_state()`, `record_run(source_id, started_at, ok)` and `runs(source_id)` (append-only per-run log, the basis of `announcement_coverage`), `last_collected_at()`. Atomic writes, UTC-pinned reads, everything under `cache.CACHE_ROOT / "pair_trading" / "headlines"`.
- [ ] D2. `test_headline_store.py` with a module-level autouse fixture depending on `isolated_cache`: write then read back across the file boundary; a second append of the same item changes nothing; month rollover; an interrupted write leaves the previous file intact.
- [ ] D3. Run the touched test file - green; verify isolation with the `--setup-show` count check (all-tests.md rule 10).

### Step E - Publisher adapter and one-shot collection

- [ ] E1. `api/data/pair_trading/headlines_feeds.py`: one adapter driven by the approved publisher rows of `sources.json`. Calls `sources.permits(source_id, "collect")` before a client exists; an unapproved publisher returns `source-not-approved` and makes no request. Allow-list projection: title, link, publication time, excerpt, publisher tags. Any other element, including a source-supplied score or sentiment, is dropped before anything is written. Reject-before-parse and size cap per design decision 12. Conditional requests (`ETag`, `Last-Modified`) where the feed supports them.
- [ ] E2. `api/scripts/pair_trading_collect_headlines.py`: one run = for each approved source fetch, project, tag (rules from the reviewed file), dedupe, append, record per-source status through `sources.record_status`, write tagging state. One failing source never stops the others. Exit-code contract as the existing one-shot precedent (`api/scripts/snapshot_liqtide.py`, re-read at Step 0.1). Modes: `--once` (default), `--retag` (explicit, records old and new rules hash), `--dry-run` (no write).
- [ ] E3. `test_headline_feeds.py`: recorded-shape RSS and Atom fixtures; no client is constructed for a `pending` source (injected factory asserted not called); a fixture carrying a source-supplied score proves the field is absent after projection and on disk; a body with an entity declaration is rejected and the source is recorded unavailable; an oversized body is rejected; a failing source leaves `last_success_at` and sets `unavailable_since`; an opt-in `-m integration` shape pin per approved publisher.
- [ ] E4. `test_headline_collect.py` with a fake clock and injected fetch: two runs, the second adds only new items; one source failing does not stop the run; exit codes.
- [ ] E5. Run the touched test files - green.

### Step F - Analytics and API

- [ ] F1. `api/analytics/pair_trading/headlines.py`: `feed(coin_id, lane, since, hide_roundups)`; `coin_state(coin_id, lane, since)` with this order: coin not collectable -> `cannot-be-collected`; every source of the lane unavailable or not approved -> `source-unavailable` with the times; otherwise `no-headlines-in-period`, naming the healthy sources the claim covers and any unavailable ones; `classify_announcement(category, tags)` -> `event_type`, `scope` (design decisions 8 and 9); `announcement_events(coin_ids, start, end) -> list[EventRecord]` (design decision 10); `announcement_coverage() -> dict[source_id, LaneCoverage]` (design decision 10a; `LaneCoverage` is defined in `api/models/pair_trading/headlines.py`).
- [ ] F2. `api/routers/pair_trading/headlines.py`: `GET /headlines?coin=&lane=&since=&hide_roundups=`; `coin` validated against the universe (404 unknown, 422 malformed); store reads only. `api/routers/pair_trading/__init__.py`: one import, one include.
- [ ] F3. `test_headline_states.py` (one seeded coin per state; an empty list never comes back without a state; a partly failed lane limits the "no headlines" claim to the healthy sources), `test_headline_router.py` (shapes, 404/422, lane filter, `since`, `hide_roundups`, `sources` and `generated_at` present), `test_announcement_events.py` (a single-coin listing and a single-coin delisting each give one record with the coin's id; a venue-wide maintenance item gives one `market-wide` record with `coin_id` None; a two-coin delisting batch gives exactly one `market-wide` record and both coins are readable from the item; every record's `id` equals its item's `id` and no id appears twice; `scheduled_for` is None when the fixture has no structured date; a single-coin caution notice yields no event record and is still in the lane), `test_announcement_coverage.py` (first and last collection times per source; a missed stretch longer than the threshold is reported as a gap with its real start and end; a source never collected has no covered span).
- [ ] F4. Add this phase's models, seeded requests and the fields `title`, `summary`, `matched_text` to the gate lists in `no_verdict.py`; run `test_no_verdict_contract.py`: green with a fixture title containing a listed word inside a `source_text` field, red when the same word is planted in `reason` or in an enum.
- [ ] F5. Run the touched test files and the three existing guards - green, existing guard files unmodified.

### Step G - Web: the side lane

- [ ] G1. `web/lib/types/pair-trading/headlines.ts`, `web/lib/api/pair-trading/headlines.ts` (through the Phase 01 client).
- [ ] G2. `web/components/pair-trading/headlines/**`: the lane with two named lists ("Headlines", "Exchange announcements"); each item shows publisher, publication time, link, coins with the rule that fired, `other_source_count` as "also reported by N other sources", the neutral event type in the announcement list, and a "market-wide" marker; a hide-round-ups switch; a filter "all coins / my two legs" read from the shared selection; the per-coin state phrase when a list is empty; the refresh control and both times (last update, last collection); on a failed poll the last data stays, dated, with the source state. Source text is rendered inside elements carrying `data-source-text`. No colour or icon encodes good or bad.
- [ ] G3. `web/app/pair-trading/layout.tsx`: mount the lane beside the view area (collapsible on a narrow screen). `views.ts` and `SectionNav.tsx` are not edited: the lane is not a view and gets no link.
- [ ] G4. Vitest: poll with fake timers (new item appears after one interval; changing the interval takes effect on the next tick; the choice survives a reload through local storage); each of the three state phrases; dedupe count text; round-up hide; failed poll keeps data; rendered-copy check that text outside `data-source-text` elements contains no listed word while a listed word inside a title is rendered untouched. Mutation-check each distinct render branch once.
- [ ] G5. Run `pnpm --filter web test` for the touched files and `pnpm --filter web exec tsc --noEmit --incremental false` - green.

### Step H - Seeder and E2E

- [ ] H1. `api/scripts/pair_trading_seed/headlines.py`: `seed(today)` writes through the real store, tagging and dedupe with fixture rules; `check(facts)` fails with the missing states unless all are present: an item per rule, a three-publisher story, a round-up, one coin in each of the three empty states, an announcement of each event type, a market-wide row, a title containing a listed word. One explicit call added to `seed_e2e_pair_trading.py`. A guarded `append_new_item()` entry for the refresh scenario (Step 0.6).
- [ ] H2. `web/e2e/pair-trading-headlines.spec.ts`: the lane is visible on `/pair-trading`, `/pair-trading/pair` and (once Phase 07 ships it) is asserted there by Phase 07; a new seeded item appears without a reload after one interval using the page clock; changing the interval changes the next poll time; last-update time shown; the three per-coin states; the story shown once with its count; round-ups hidden on request; both lanes separately named; no sentiment or importance mark; exactly the built views exist and no new navigation link appeared; visible text outside source-text elements contains no listed word.
- [ ] H3. `test_seed_headlines.py`: `check()` is proven to fail when a designed state is removed.
- [ ] H4. Run the seeder test and `cd web && SCREENER_REFRESH_WORKER=0 pnpm test:e2e -- pair-trading-headlines` - green.

### Step I - Exchange-announcement adapters (only after Phase 02 is VERIFIED and each host has an approved `budget_shares.json` row)

- [ ] I1. One `api/data/pair_trading/announcements_<venue>.py` per approved venue, nothing for an unapproved one. Each: `sources.permits` first; `budget.acquire(host, weight, caller="headlines", timeout_s=...)` before every request and `budget.report(...)` after; a `Refused` grant records the source as not collected this run and makes no request; allow-list projection (title, link, publication time, venue category, structured date fields); category mapping table from Step 0.3.
- [ ] I2. `test_announcement_<venue>.py` per adapter: recorded-shape fixture; no request without approval; no request when the budget refuses; a 429 is reported to the budget and stops that host for the run; unmapped category -> `other`; opt-in `-m integration` shape pin.
- [ ] I3. Register the adapters in the collection script by explicit import; add the venue rows to `sources.json`; add one `budget_shares.json` row per announcement host that has none, with the owner's approval reference (REF 9 shape).
- [ ] I4. Run the touched test files - green.

### Step J - Accuracy evidence (AC-11, Hybrid)

- [ ] J1. Development sample: titles collected from approved sources, used at Step 0.7 and Step B to write the rules. It is not the evaluation sample.
- [ ] J2. Evaluation sample: real titles collected after the rules file is frozen (its hash recorded). It must contain, for every coin with `ordinary_word_ticker` or `ordinary_word_name` true, titles in which that word appears, both as the coin and as the ordinary word where real examples exist; the collection window is extended until every such coin is represented, and no such coin is left out. Proposed size: at least 500 titles; the actual date range and size are recorded.
- [ ] J3. Labels (which coins each title is about) are drafted without looking at the tagger's output and stored with the sample in `fixtures/headlines/` (or under the cache root if the owner declined the commit). The owner confirms the labels once; the confirmation is recorded with the sample's hash.
- [ ] J4. `api/scripts/pair_trading_headline_accuracy.py`: runs the tagger over the sample and writes, with the sample's date, size and hash and the rules hash: share of produced tags that are correct, share of labelled mentions that were missed, and the list of wrong tags on ordinary-word coins. `test_headline_accuracy.py` asserts that this list is empty on the stored sample.
- [ ] J5. If a wrong tag on an ordinary-word coin is found, the rule is tightened, the rules hash changes, and the measurement is repeated on a freshly collected evaluation sample; both runs are recorded. Figures are reported as measured; no pass mark is invented for the two shares.

### Step K - Owner-PC live run and scheduler

- [ ] K1. `deploy/pair-trading/start-pair-headlines.ps1` (runs the one-shot, logs, exit code), `register-headlines-task.ps1` (a task every 5 minutes; run by the owner, never by a worker), `README-headlines.md` (what it calls, how to stop it, where the data lives).
- [ ] K2. Owner runs the one-shot by hand on the PC: real items from each approved source in the store; `/headlines` shows them; the status panel shows each source's state.
- [ ] K3. Owner registers the task (hard stop: scheduled-task registration). After at least one hour: collection times advance, no source halted by the budget, the lane updates without a reload.
- [ ] K4. Recorded in the report: item counts per source, at least one real cross-publisher story if three publishers are approved (otherwise stated as fixture-only), at least one real market-wide announcement row (if none occurred, collection continues and the phase stays at 🧪 TESTING until one is recorded), the opt-in integration pins' output.

### Step L - Close

- [ ] L1. Full gates once (Exit Gate).
- [ ] L2. Proposed text for `deploy/README.md` and `process/context/data-sources/all-data-sources.md` handed to the Master Planner in the report; those files are not edited here.

---

## Acceptance Criteria

| ID | Criterion | Proven by |
|---|---|---|
| P05-1 (AC-10) | New items appear without a page reload within the refresh interval; default 300 s; the interval can be changed and the change takes effect; the last update time is shown | `pair-trading-headlines.spec.ts` refresh scenario; vitest fake-timer tests |
| P05-2 (AC-11, rules) | A headline is tagged only when a stated rule fires and the rule is shown; an ordinary word that is also a coin name, with no supporting rule, stays untagged | `test_headline_tagging.py`; E2E |
| P05-3 (AC-11, accuracy) | On the hand-labelled real sample covering every ordinary-word coin: zero wrong tags on those coins; correct and missed shares recorded with sample date and size; owner confirmed the labels | `test_headline_accuracy.py`; accuracy script output in the report; owner confirmation (Hybrid) |
| P05-4 (AC-11, dedupe) | The same story from several publishers appears once with a source count; round-ups are marked and can be hidden | `test_headline_dedupe.py`; E2E |
| P05-5 (AC-11, AC-19) | No sentiment or importance mark anywhere, including one supplied by a source; source text is shown verbatim and is the only text exempt from word checks | `test_headline_feeds.py` projection test; `test_no_verdict_contract.py`; rendered-copy checks |
| P05-6 (AC-12) | Per coin the lane distinguishes "no headlines in this period", "cannot be collected for this coin" and "source unavailable"; an empty list never appears without one | `test_headline_states.py`; E2E |
| P05-7 (SPEC outcome 18) | Exchange announcements are a separate, named lane with a neutral event type taken from the venue's own category | `test_announcement_*.py`; E2E |
| P05-8 (REF 11.3, 11.4) | Market-wide announcement rows are collected and returned; `announcement_events` returns one record per announcement with the item's id; `announcement_coverage` reports each source's covered span and gaps | `test_announcement_events.py`, `test_announcement_coverage.py`; real market-wide row recorded at K4 |
| P05-9 (C-12, C-10) | No request to an unapproved source; every venue-host request passes the budget | `test_headline_feeds.py`, `test_announcement_<venue>.py` |
| P05-10 (AC-20, own sources) | One failed or stale source leaves the lane open with that source marked and the last data dated; other sources unaffected | `test_headline_collect.py`, `test_headline_states.py`, vitest failed-poll test |
| P05-11 | The lane is a side lane: no fourth view, no new navigation link | E2E absence assertion |
| P05-12 (real data) | Real items from at least one approved publisher and one approved announcement source flow on the owner's PC | Step K record |

---

## Exit Gate

Run once, after the last edit, from the repo root (RT4 plus Playwright):

```bash
uv run --project api pytest api/tests/pair_trading -q
# Expected: all passed

UV_FROZEN=1 uv run --project api pytest api/ -q
# Expected: no failure beyond the saved baseline

pnpm --filter web test
# Expected: no failure beyond the saved baseline

pnpm --filter web exec tsc --noEmit --incremental false
# Expected: exit 0

cd web && pnpm build:islands
# Expected: exit 0 (no island is added in this phase)

cd web && SCREENER_REFRESH_WORKER=0 pnpm test:e2e -- pair-trading-headlines pair-trading-screen pair-trading-pair pairs
# Expected: all pass; pairs.spec.ts unmodified; earlier section specs unmodified by this phase

git diff --stat <base>..HEAD -- api/routers/pairs.py web/app/pairs web/components/pairs api/analytics/attention api/data/attention api/data/pair_trading/budget.py api/models/pair_trading/common.py api/models/pair_trading/events.py web/lib/pair-trading/selection.ts .github
# Expected: empty

git status --porcelain api/data/cache
# Expected: empty (collected headlines are not tracked)
```

- All checklist items checked, including Steps I, J and K with their records.
- Accuracy figures, sample date, size and hashes, and the owner's label confirmation are in the report.
- Regression: the section's earlier E2E specs and `/pairs` pass unchanged.
- Independent tester re-ran the gates; the owner used the lane on the PC and confirmed (User Confirmation).
- Phase report written to the report destination above.

What green proves: AC-10, AC-11, AC-12 and this phase's part of AC-19 and AC-20; real items flow from the approved sources. What it does not prove: tagging accuracy outside the sampled period; coverage of publishers or venues that were not approved; the Timeline's drawing of these rows (Phase 07).

---

## Blockers That Would Justify BLOCKED Status

- Phase 01 not VERIFIED, the validate-contract still a placeholder, or no "ENTER EXECUTE MODE" from the owner.
- No publisher approved, or no announcement source approved: fixture steps can finish, the phase stays at 🧪 TESTING and is not marked VERIFIED on fixtures or on "source not approved" states.
- Phase 02 not VERIFIED, or an announcement host without an owner-approved `budget_shares.json` row: Step I cannot start for that host, so without at least one approved announcement host the announcement lane has no real data and the phase cannot be VERIFIED.
- A wrong tag on an ordinary-word coin that no stated rule can remove without making the coin `cannot-be-collected`: the coin is set to `cannot-be-collected`, which is allowed; BLOCKED only if the owner rejects that outcome.
- The owner has not confirmed the sample's labels.
- Verbatim source text in fixtures trips an existing guard and cannot be stored outside its scan scope (Step 0.5).
- A safe feed parser would need a new dependency and the owner has not agreed.
- A needed edit falls outside the Phase 05 registry rows.

---

## Phase Loop Progress

Orchestrator reads this before deciding which subagent to spawn next. The canonical 7-step inner loop
`R → I → P → PVL → E → EVL → UP` SKIPS SPEC (SPEC ran once in the outer program loop).

- [ ] 1. RESEARCH — research-agent: Step 0 done; upstream reports read; test context loaded; plan drift checked; approval requests shown to the owner
- [ ] 2. INNOVATE — innovate-agent: store layout, dedupe parameters and E2E refresh mechanics confirmed against the contracts REF; Decision Summary written
- [ ] 3. PLAN-SUPPLEMENT — plan-agent: this plan updated with research gaps; Inner Loop Refresh Note if sections changed (or "n/a — research clean")
- [ ] 4. PVL — vc-validate-agent: full V1-V7; validate-contract written per `.claude/skills/vc-validate-findings/references/example-validate-output.md` (Status / Gate / Plan updates applied / Execute-agent instructions / Test gates / High-risk pack / Backlog artifacts / Known gaps / Accepted by); then STOP for the owner
- [ ] 5. EXECUTE — only after the owner's "ENTER EXECUTE MODE" for Phase 05; all checklist items done; per-step test gates green
- [ ] 6. EVL — independent tester: all gates green; regression checked; EVL HANDOFF SUMMARY written
- [ ] 7. UPDATE PROCESS — phase report written, umbrella state updated, commit done; then STOP for the owner

**Validate-contract required before execute.** If step 4 (PVL) is unchecked or `## Validate Contract`
reads "(placeholder — vc-validate-agent writes this section before EXECUTE)", the orchestrator must
spawn vc-validate-agent first. A partial contract missing Plan updates applied / Execute-agent
instructions / Test gates is treated as a placeholder. This program is supervised: a written contract
is still not permission to execute.

---

## Touchpoints

- Created: the Phase 05 rows of `phase-blast-radius-registry.md` (listed under Blast Radius above).
- Edited by transfer, own lines only: `api/routers/pair_trading/__init__.py`, `api/scripts/seed_e2e_pair_trading.py`, `api/data/pair_trading/sources.json`, `api/tests/pair_trading/no_verdict.py`, `test_no_verdict_contract.py`, `web/app/pair-trading/layout.tsx`, `api/data/pair_trading/budget_shares.json` (announcement host rows).
- Read only: `api/data/pair_trading/sources.py`, `identity.py`, `universe.py`, `budget.py`; `api/models/pair_trading/common.py`, `events.py`; `api/data/cache.py` helpers; `web/lib/pair-trading/selection.ts`, `web/lib/api/pair-trading/client.ts`; `api/scripts/snapshot_liqtide.py` (exit-code pattern); the existing guard tests; the perp lane's plan.
- External hosts (each only after its own approval): one per approved publisher feed; `api.bybit.com`, `www.okx.com` and the documented KuCoin, Bitget and Bithumb announcement hosts.

---

## Public Contracts

- New: `GET /api/pair-trading/headlines?coin=&lane=&since=&hide_roundups=` returning `HeadlinesResponse`; `api/analytics/pair_trading/headlines.py :: announcement_events(coin_ids, start, end) -> list[EventRecord]` (ids equal `HeadlineItem.id`), `announcement_coverage() -> dict[source_id, LaneCoverage]`, and `feed(...)`, `coin_state(...)` for Phase 07; the components under `web/components/pair-trading/headlines/` for reuse by the Phase 07 evidence panel; store subtree `cache/pair_trading/headlines/`; the scheduled one-shot `pair_trading_collect_headlines.py`.
- No new environment name and no new URL selection parameter. The refresh interval is browser-local.
- Unchanged: every existing route, response and page; `common.py`, `events.py`, `selection.ts`; the three views and their navigation; `/pairs`; the three existing guard tests.
- Compatibility rule for Phase 07: the item and state models are extended only by adding fields; `announcement_events` keeps its signature. Phase 09 fails each headline source in turn through the same status path.
- Contract point CR-05-1 resolved 17-11-26 (REF 9): budget shares for this phase's venue hosts are rows this phase adds to `budget_shares.json`; `budget.py` is not edited.

---

## Verification Evidence

| Gate / Scenario | Strategy | Proves SPEC criterion |
|---|---|---|
| `pair-trading-headlines.spec.ts` refresh scenario (seeded new item after one interval, interval change, last-update time) + vitest fake-timer tests | Fully-Automated | AC-10 |
| `test_headline_tagging.py` (bracketed ticker, each rule, common-word false match stays untagged, supporting phrase) + E2E rule shown | Fully-Automated | AC-11 (rule leg) |
| `test_headline_dedupe.py` (three-publisher duplicate, round-up) + E2E | Fully-Automated | AC-11 (dedupe leg) |
| `test_headline_feeds.py` source-supplied score absent after projection and on disk + `test_no_verdict_contract.py` | Fully-Automated | AC-11 (no mark), AC-19 (this phase) |
| `test_headline_accuracy.py` on the stored labelled sample (zero wrong tags on ordinary-word coins) + accuracy script figures with sample date and size + owner's one-time label confirmation | Hybrid | AC-11 (accuracy leg) |
| `test_headline_states.py` (one seeded coin per state; no bare empty list) + E2E | Fully-Automated | AC-12 |
| `test_announcement_<venue>.py` recorded shapes + opt-in `-m integration` pins on the owner's PC | Hybrid | SPEC outcome 18; C-12; C-10 |
| `test_announcement_events.py`, `test_announcement_coverage.py` + real market-wide row recorded at Step K | Fully-Automated plus owner-PC record | feeds AC-17 (Phase 07) |
| `test_headline_collect.py`, vitest failed-poll test | Fully-Automated | AC-20 (this phase's sources) |
| Owner-PC run: real items from approved publisher and announcement sources, scheduler running | Hybrid | program real-data rule |

Manual test for the owner after EVL: open `/pair-trading` over Tailscale, read the lane, pick two legs and switch the filter to "my two legs", change the refresh interval, wait for one update, open a coin with a common-word name and read its state, hide round-ups, open one announcement link.

---

## Test Infra Improvement Notes

(none identified yet)

---

## Resume and Execution Handoff

- Selected plan file path: `process/features/pair-trading/active/pair-trading_16-11-26/phase-05-headlines_PLAN_16-11-26.md`
- Last completed step: not started (plan drafted 16-11-26)
- Validate-contract status: pending
- Supporting context files loaded: the umbrella plan; `pair-trading-contracts_REF_16-11-26.md`; `phase-blast-radius-registry.md`; `phase-01-identity_PLAN_16-11-26.md`; the frozen SPEC. To load at RESEARCH: `process/context/all-context.md`, `architecture.md`, `operating-instructions.md`, `decisions.md`, `data-sources/all-data-sources.md`, `tests/all-tests.md`, the Phase 01 and Phase 02 reports.
- Execute anchor: `process/features/pair-trading/active/pair-trading_16-11-26/phase-05-headlines_PLAN_16-11-26.md`
- Supporting phase files: `process/features/pair-trading/active/pair-trading_16-11-26/pair-trading-contracts_REF_16-11-26.md`, `process/features/pair-trading/active/pair-trading_16-11-26/phase-blast-radius-registry.md`, `process/features/pair-trading/active/pair-trading_16-11-26/pair-trading-umbrella_PLAN_16-11-26.md`
- Open items a fresh agent must check first: the approved `budget_shares.json` rows for the announcement hosts (REF 9); the owner's answer on committing the labelled sample; which sources are approved.
- Next step: when the umbrella's default order reaches Phase 05 (or the owner starts it earlier, after Phase 02), spawn the research agent for RESEARCH (Step 0). Do not execute without PVL and the owner's "ENTER EXECUTE MODE" for Phase 05 (RIPER-5).

---

## Validate Contract

(placeholder — vc-validate-agent writes this section before EXECUTE)
