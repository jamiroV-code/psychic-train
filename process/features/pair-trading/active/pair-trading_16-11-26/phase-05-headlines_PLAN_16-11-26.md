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
**Status**: ✅ VERIFIED 09-12-26 (05a PR #275 merged `916f1a58`; 05b PR #276 merged `8c12a093`, owner preview "works" 2026-12-09; live fix PR #277 merged `5c60ce53`)
**Phase status:** ✅ VERIFIED (05a + 05b; AC-10 proven by E2E and owner preview; AC-11 rules approved by the owner (Q-B9, rules hash `8de3da87`) on the committed sample; the real 500-title sample is collected now and evaluated later)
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

Phase 05a (owner split Q8): all seven steps done 09-12-26.

- [x] 1. RESEARCH — 05a: owner research translated, repo alignment notes (supplement 09-12-26)
- [x] 2. INNOVATE — 05a: skipped by owner answers Q1-Q10 (decisions recorded in the 05a section)
- [x] 3. PLAN-SUPPLEMENT — 05a: reconciled steps 0-13
- [x] 4. PVL — 05a: Gate PASS after fix cycle 1 (09-12-26)
- [x] 5. EXECUTE — 05a: `f2fba868`..`c67043fc` (owner "ENTER EXECUTE MODE" for 05a)
- [x] 6. EVL — 05a: EVL + review PASS (fixes `9d7970d9`, `29238502`, `32cbe33d`; 29 mutants, survivors killed)
- [x] 7. UPDATE PROCESS — 05a: report `phase-05-headlines_REPORT_16-11-26.md` (05a section), umbrella and registry updated 09-12-26

Phase 05b:

- [x] 1. RESEARCH — 05b: owner research reused (not redone); public docs/terms pages of the approved 05b hosts read 09-12-26 where marked [unverified] (section "Phase 05b Plan Supplement")
- [x] 2. INNOVATE — 05b: skipped (the supplement fixed parser, runner and UI defaults as recommended owner options)
- [x] 3. PLAN-SUPPLEMENT — 05b: `## Phase 05b Plan Supplement (09-12-26)` written; owner answers Q-B1..Q-B12 recorded 09-12-26 (section 13)
- [x] 4. PVL — 05b: `## Validate Contract (Phase 05b, 09-12-26)` written; contract changes CR-P05-10..CR-P05-18 in the REF; STOP for the owner
- [x] 5. EXECUTE — 05b: owner "ENTER EXECUTE MODE" after Main's 13 probes P-1; PR #276 (deviations D-P05b-1..3; CFTC UA fix `ddcd7fcc`)
- [x] 6. EVL — 05b: EVL + review PASS `698d99e5` (EVL-05b-1 Medium, EVL-05b-2 Low fixed; 31 mutants, 5 of 6 survivors killed, 6th equivalent)
- [x] 7. UPDATE PROCESS — 05b: report 05b section + phase close 09-12-26; Phase 05 ✅ VERIFIED (owner preview "works" 2026-12-09; PR #276 merged `8c12a093`; live fix PR #277 merged `5c60ce53`)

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
- Last completed step: Phase 05 UPDATE PROCESS 09-12-26 (Phase 05 ✅ VERIFIED: 05a PR #275 `916f1a58`; 05b PR #276 merged `8c12a093`, live fix PR #277 merged `5c60ce53`, CI main green)
- Validate-contract status: 05a Gate: PASS (used up); 05b Gate: PASS (used up)
- Supporting context files loaded: the umbrella plan; `pair-trading-contracts_REF_16-11-26.md`; `phase-blast-radius-registry.md`; `phase-01-identity_PLAN_16-11-26.md`; the frozen SPEC. To load at RESEARCH: `process/context/all-context.md`, `architecture.md`, `operating-instructions.md`, `decisions.md`, `data-sources/all-data-sources.md`, `tests/all-tests.md`, the Phase 01 and Phase 02 reports.
- Execute anchor: `process/features/pair-trading/active/pair-trading_16-11-26/phase-05-headlines_PLAN_16-11-26.md`
- Supporting phase files: `process/features/pair-trading/active/pair-trading_16-11-26/pair-trading-contracts_REF_16-11-26.md`, `process/features/pair-trading/active/pair-trading_16-11-26/phase-blast-radius-registry.md`, `process/features/pair-trading/active/pair-trading_16-11-26/pair-trading-umbrella_PLAN_16-11-26.md`
- Open items after close (not blocking): AC-11 real 500-title accuracy sample (collect now, evaluate later); `sec-submissions` job off until CIKs; optimism status pending (page format only); GDELT may stay rate-limited (shared IP?); backlog `e2e-seed-time-of-day-drift_NOTE_09-12-26.md`, `api-restart-after-merge_NOTE_09-12-26.md`, `per-run-burst-vs-share_NOTE_09-12-26.md`.
- Next step: none for Phase 05 (closed). Program next: see the umbrella Current Execution State (Phase 07 Timeline or curation batches B03-B08).

---

## Validate Contract

(placeholder — vc-validate-agent writes this section before EXECUTE)

## Phase 05 Research Findings and Plan Supplement (09-12-26)

Source: owner research "Pair Trading Headlines Architecture" (09-12-26), translated from Dutch; rows, claims, recommendations and citation numbers `[n]` are kept as written. The local-verification anchors were filled from `main` at `8b406b99` (read-only). Where the research conflicts with the repo or with this plan's rules, the research is left unchanged and the conflict is listed under Repo alignment notes; affected rows and steps carry the marker **[RA-x]**.

### 1. Source table (sources.json and budget_shares.json proposal at a ~10% limit)

Every new host outside the existing api.bybit.com share is an explicit **owner stop** before activation. Paid tiers, bot-check bypasses and DefiLlama are excluded. Retired or legally blocked sources are not included: CoinDesk Data Free (stopped 21-05-2026 [2]), CryptoPanic Free (stopped 01-04-2026 according to 2026 sources [5]), OFAC RSS (stopped 31-01-2025 [117]), Finnhub self-serve (personal use only [102]), Tree News (paid WS [103]), CoinDesk/Cointelegraph/The Block/CryptoSlate RSS [7], DAO Discourse forums [114].

| Host (budget_shares.json) | Lane / endpoint | Key? | Rate limit (documented / estimate) | 10% share (req/min) | Poll (s) | Terms: display and retention | Status |
| :-- | :-- | :-- | :-- | :-- | :-- | :-- | :-- |
| api.bybit.com **[RA-b] [RA-c]** | Exchange: GET /v5/announcements/index and /v5/market/instruments-info [24] | No [29] | 600 / 5 s per IP (120 req/s) [31] | 720.0 (existing) [23] | 15 | No repackaging/resale; §6.9 no commercial exploitation; no retention clause [19]. | **EXISTING / OWNER REVIEW** |
| api.okx.com | Exchange: GET /api/v5/support/announcements [32] | No | ~5 / 2 s per IP (CCXT estimate; not directly in docs) [35] | 15.0 (n/a) | — | **§9.4(a) forbids display/distribution to third parties without written consent** [11]. | **NO-GO** |
| api.kucoin.com **[RA-c]** | Exchange: GET /api/v3/announcements [14] | No | 2000 weight / 30 s (w=20 -> 100 / 30 s) [14] | 20.0 [23] | 15 | Limited licence; full ToS art. 88 blocked for bot reading, check by hand [16]. | **OWNER STOP** |
| api.bitget.com **[RA-c]** | Exchange: GET /api/v2/public/annoucements (or /v3/...) [18] | No | 20 req/s per IP (V2 docs) [18] | 120.0 [23] | 15 | API Terms §3.1 limits use to the Platform; check full ToS and API terms by hand [15]. | **OWNER STOP** |
| api.bithumb.com | Exchange: GET /v1/notices (1/s) and /v1/market/virtual_asset_warning (150/s) [49] | No | 1 req/s notices / 150 req/s market [49] | 6.0 / 900.0 [23] | — | Open API terms forbid reproduction, distribution and profit-making use [12]. | **NO-GO (public)** |
| api.upbit.com | Exchange: /v1/market/all?is_details=true (WS Announcement needs a key) [57] | No / Yes | 10 req/s per IP REST (external docs) [62] | 60.0 [23] | — | Open API terms forbid reproduction, distribution and commercial use [64]. | **NO-GO** |
| Coinbase Market Data | Exchange public market data | No | ~10 req/s per IP (external guide) [77] | 60.0 [23] | — | Market Data Terms strictly forbid third-party display and Derived Works [78]. | **NO-GO** |
| data-api.binance.vision **[RA-c]** | Diff: GET /api/v3/exchangeInfo (w=20) [72] | No | 6000 weight/min per IP (300 req/min) [73] | 30.0 [23] | 30 | **CC BY-NC-SA 4.0** (Aug 2026): strictly non-commercial + attribution Binance Vision + share-alike [76]. | **OWNER STOP** |
| Hyperliquid Info API **[RA-c]** | Diff: POST /info (meta, spotMeta) [93] | No | 1200 weight/min per IP (w=20 -> 60/min, external docs) [95] | 6.0 [23] | 30 | Open L1 metadata; interface terms without an explicit display licence + geo restrictions [99]. | **OWNER STOP** |
| www.sec.gov + data.sec.gov **[RA-a]** | Reg/filings: browse-edgar 8-K/S-1 Atom, /news/pressreleases.rss, submissions JSON [125] | No (User-Agent required) [131] | 10 req/s shared across all of sec.gov [130] | 60.0 (shared) [23] | 60 | US Gov public domain; free display and retention [10]. | **GO (owner stop)** |
| www.federalreserve.gov | Macro: /feeds/press_all.xml, /feeds/press_monetary.xml, /feeds/speeches.xml [132] | No | Undocumented (conservative assumption 1 req/s) [23] | 6.0 [23] | 120 | US Gov public domain; free display and retention [10]. | **GO (owner stop)** |
| www.cftc.gov | Reg: /RSS/RSSGP/rssgp.xml, /RSS/RSSST/rssst.xml [134] | No | Undocumented (conservative assumption 1 req/s) [23] | 6.0 [23] | 300 | US Gov public domain; free display and retention. | **GO (owner stop)** |
| www.bls.gov | Macro: /feed/bls_latest.rss [135] | No | Undocumented (conservative assumption 1 req/s) [23] | 6.0 [23] | 120 | US Gov public domain; free display and retention. | **GO (owner stop)** |
| www.ecb.europa.eu | Macro: /rss/press.html [137] | No | Undocumented (conservative assumption 1 req/s) [23] | 6.0 [23] | 300 | Free use allowed with ECB attribution (per AWS audit Oct 2026) [10]. | **GO (owner stop)** |
| api.gdeltproject.org | Publisher wire: GET /api/v2/doc/doc (mode=artlist&format=json) [118] | No | Fair use (no documented figure; assumption 1 req/s) [23] | 6.0 [23] | 900 | Unrestricted commercial/redistribution licence; attribution + link to gdeltproject.org required [22]. Metadata only. | **GO (owner stop)** |
| rekt.news | Security publisher: GET /rss/feed.xml [124] | No | Undocumented (conservative assumption 0.5 req/s) [23] | 3.0 [23] | 300 | **Terms explicitly exempt RSS** from the reproduction ban; keep attribution + link, no logo [20]. | **GO (owner stop)** |
| github.com | Protocol releases: GET /{org}/{repo}/releases.atom [154] | No | Web Atom (ETag/304; assumption 1 req/s) [23] | 6.0 (4.0 rpm for 20 repos) [23] | 300 | Public OSS release metadata + outbound link. | **GO (owner stop)** |
| api.github.com **[RA-d]** | Security: GET /advisories [159] | Optional free PAT | 60/hour (keyless) or 5000/hour (PAT); 304 = 0 quota [157] | 0.1 (keyless) / 8.33 (PAT) [23] | 600 | GitHub ToS §H API use (no resale of the GitHub service; full §H to be verified locally) [160]. | **GO (owner stop)** |
| hub.snapshot.org | Governance: POST /graphql (batched proposals) [116] | No (or free key) | 100 req/min keyless (200k/month with key) [115] | 10.0 [23] | 120 | Open governance API; no formal ToS page found, owner checks + proposal link [116]. | **GO / OWNER STOP** |
| status.kraken.com, status.coinbase.com, status.solana.com, status.base.org | Status (4 hosts): GET /api/v2/incidents.json [139] | No | 1 req/s per IP per host (60 s rolling, v2 reference) [144] | 6.0 per host [23] | 60 | Public service status; factual incident metadata + status link [139]. | **GO (owner stop)** |
| status.arbitrum.io, status.optimism.io | Status (2 hosts): GET /v3/summary.json [147] | No | Undocumented (conservative assumption 1 req/s) [23] | 6.0 per host [23] | 60 | Public service status; factual incident metadata + status link [147]. | **GO (owner stop)** |
| dlnews.com | Publisher RSS: GET /rss/ [109] | No | Undocumented (conservative assumption 0.5 req/s) | 3.0 | 300 | **Personal/non-commercial only**: explicit licence for headlines + links + attribution; commercial use forbidden [110]. | **OWNER STOP (NC only)** |

### 2. Step-to-code map and F-1..F-8 verification matrix (verified on main `8b406b99`)

The research could not read github.com/jamiroV-code/psychic-train externally [1]; status and rule mapping below were checked against the local checkout. Umbrella rules F-1..F-8 are under `## Global Constraints` > "Freshness and platform rules for Phases 05-09" (umbrella plan lines 333-340); this plan's Entry Gate line "Freshness rules (added 07-12-26)" (line 126) requires this mapping.

| Phase 05 part | Intended path / module on main | Verified status on main | Contract / rules link |
| :-- | :-- | :-- | :-- |
| 1. Source definitions and host metadata | `api/data/pair_trading/sources.json` | **exists**; no headline/announcement rows yet (Bybit is present only as `bybit-instruments`, `bybit-spot`, `bybit-linear`, `bybit-activity`) -> extend with approved Phase 05 hosts (attribution, terms tier, poll). Edited by transfer, own lines only (plan Blast Radius). | REF §6 (source registry) and §15 (change control); F-8 (free tiers only); research: no DefiLlama/paid |
| 2. Rate-limit shares (10% cap) **[RA-a] [RA-b]** | `api/data/pair_trading/budget_shares.json` | **exists** (`as_of` 2026-11-21; rows for api.binance.com, api.bybit.com, www.bitstamp.net, api.coingecko.com, api.kraken.com, ...) -> one new row per approved host (Entry Gate, Step I); `api.bybit.com` row exists: 50 requests per 5 s = 600 req/min, shared by all Bybit callers | REF §9 (venue budget protocol), REF §15 CR-05-1 (resolved 17-11-26); F-5 (calls via `budget.acquire/report`) |
| 3. Budget enforcement and 429/403 backoff **[RA-a]** | `api/data/pair_trading/budget.py` | **exists, read-only for this phase** (plan: "This phase never edits `budget.py`"; Exit Gate diff check). Already has `BACKOFF_S = {429: 60.0, 403: 600.0, 418: 3600.0}` (10-min Bybit 403 stop present). Budget is keyed per host; there is no shared-domain key for sec.gov | REF §9; F-5; registry forbidden list |
| 4. Dataset registration and retention | `api/data/dataset_registry.py` (under `api/data`, not `pair_trading/`) | **exists**; 2 `pair_trading` specs today (`pair_trading_collector`, `pair_trading_supply_archive`, both `observe_only`) -> register headlines / announcements datasets with `observe_only`, `retryable_manually=False` | REF §11; F-1; Entry Gate line "Freshness rules (added 07-12-26)" |
| 5. Collector jobs (3 speed tiers) **[RA-c]** | `api/data/pair_trading/collector_jobs.py` (+ `collector.py`) | **exists**; `Job(cadence_s: int)`, runner tick `TICK_S = 10.0`; shortest existing job is the 1m bar forward sweep every 5 min. This plan collects headlines through the scheduled one-shot `api/scripts/pair_trading_collect_headlines.py` (task every 5 min, Step K1), not through `collector_jobs.py` | F-5 (restart collector after `collector_jobs.py` changes; CoinGecko only via `coingecko_client`); F-3 storage via `cache.cache_root()` and `_atomic_write_json` / `_atomic_write_bytes` (`api/data/cache.py`) |
| 6. Ticker disambiguation and dedupe | Plan names: `api/analytics/pair_trading/headline_tagging.py`, `headline_dedupe.py`, `api/data/pair_trading/headline_tag_rules.json` (research suggested `headlines_normalizer.py`) | **new** (none exist) | REF §11.1 (headline item), §11.3/11.4 (market-wide scope, `EventRecord`) |
| 7. No-verdict filter and attribution guard | `api/tests/pair_trading/no_verdict.py`, `test_no_verdict_contract.py` (edited by transfer, own lines); models in `api/models/pair_trading/headlines.py` | gate lists **exist**; headline models **new** | REF §13 (no-verdict word lists); F-2 (`chart_health` vetted against `no_verdict.py`); F-7 |
| 8. API routes and timeline composer pins **[RA-f]** | `api/routers/pair_trading/headlines.py` (**new**; router package today: `collection, conditions, pair, screen, supply, universe`); `api/routers/pair_trading/__init__.py` (one import, one include) | No timeline composer exists on main (`web/components/pair-trading/timeline/` absent; Phase 07 not built). Phase 05 delivers `GET /api/pair-trading/headlines`, `announcement_events`, `announcement_coverage` and the side lane; the Timeline draws them in Phase 07. Add `/api/pair-trading/headlines` to `PHASE_01_PATHS` in `api/tests/pair_trading/test_universe_router.py` | REF §11.3/11.4; F-1, F-2; registry Phase 05 and Phase 07 sections |

### 3. Blast radius (Phase 05)

| Scope / layer | Files and systems touched (verified on main) | Risks and hard limits |
| :-- | :-- | :-- |
| **Process-only PR (this step)** | Only `process/features/pair-trading/active/pair-trading_16-11-26/phase-05-headlines_PLAN_16-11-26.md`. `phase-blast-radius-registry.md` Phase 05 section already lists every path below; no sync needed. | **Zero** source edits, no live API calls, no writes to live data folders. |
| **Configuration (implementation PR)** | `api/data/pair_trading/sources.json`, `api/data/pair_trading/budget_shares.json` (by transfer, own rows). | Only owner-approved hosts; never OKX, Coinbase, Upbit, Bithumb (public), DefiLlama or paid tiers. |
| **Backend and collectors** **[RA-a] [RA-c]** | Research: `budget.py` (if a shared sec.gov key or 10-min backoff is missing), `dataset_registry.py`, `collector_jobs.py`, new normalizer/disambiguator/no-verdict validator, pair-trading router. Repo: `budget.py` and `collector_jobs.py` are not in this plan's blast radius; new files are `headlines_feeds.py`, `announcements_<venue>.py`, `headline_store.py`, `headline_tag_rules.json`, `api/analytics/pair_trading/headlines.py`, `headline_tagging.py`, `headline_dedupe.py`, `api/models/pair_trading/headlines.py`, `api/routers/pair_trading/headlines.py`, `api/scripts/pair_trading_collect_headlines.py` (+ seed and accuracy scripts); `api/data/dataset_registry.py` for F-1. | Every venue call via `budget.acquire/report`; CoinGecko only via `coingecko_client`; no article body stored; no bot-check bypass. |
| **Secrets and Linux CI** **[RA-d]** | Optional free keys (only if the owner chooses a GitHub PAT) + `SEC_EDGAR_USER_AGENT` env var. DPAPI exists today only in `coingecko_store.py`. | Anything DPAPI-encrypted locally **must** have an off-Windows seed skip so Linux CI does not fail (lesson from Phases 06/08). |
| **Tests and E2E** **[RA-e]** | `api/tests/pair_trading/test_universe_router.py`, new Phase 05 tests under `api/tests/pair_trading/`, `web/e2e/pair-trading-headlines.spec.ts`. | New routes must be added to `test_universe_router.py`; E2E must run with `COMPARISON_E2E=1` (read by `api/scripts/seed_e2e_cache.py`). |

### 4. Ordered test-first steps with targeted test commands (for implementation after PVL)

Implement only after PVL approval, strictly test-first in this order. Paths below are the research's names, re-rooted to `api/tests/pair_trading/` **[RA-e]**; the plan's own test files are named in brackets.

1. **Schema and budget-share contract tests (CR-05-1)** **[RA-a] [RA-b]**: first verify that every active host in `sources.json` has a ~10%-compliant row in `budget_shares.json`, that api.okx.com, Coinbase, Upbit and DefiLlama are blocked/absent, and that every host has a non-empty attribution and terms tier. `pytest api/tests/pair_trading/test_headlines_sources_budget.py -q` (plan: `test_headline_feeds.py`, `test_announcement_<venue>.py`).
2. **Budget enforcement and conditional GET (304) tests (fully mocked, zero live calls)**: every source call goes through `budget.acquire` / `budget.report`; on HTTP 304 with If-None-Match/If-Modified-Since no payload is parsed; sec.gov always sends a valid User-Agent; 403/429 backoff is honoured. `pytest api/tests/pair_trading/test_headlines_collectors.py -q` (plan: `test_headline_feeds.py`, `test_headline_collect.py`).
3. **Instrument diff, ticker disambiguation and dedupe tests**: on a fixed fixture set, ambiguous tickers (LINK, NEAR, GAS, ONE, OP, ARB, SUI) give no false positives in ordinary sentences; Chainlink/$LINK/LINKUSDT do match; instrument diffs emit new or closed contracts; cross-source duplicates merge under the earliest `first_seen_utc`. `pytest api/tests/pair_trading/test_headlines_normalizer.py -q` (plan: `test_headline_tagging.py`, `test_headline_dedupe.py`).
4. **No-verdict word-list and metadata-only tests (REF §13)**: generated labels and categories contain no forbidden verdict word from section 13 and no body field is stored. `pytest api/tests/pair_trading/test_headlines_no_verdict.py -q` (plan: `test_no_verdict_contract.py`, Step F4).
5. **DPAPI off-Windows seed-skip test (Linux CI safety)** **[RA-d]**: if an optional free key (such as a GitHub PAT) is configured, the seed step skips cleanly off Windows (`sys.platform != "win32"`). `pytest api/tests/pair_trading/test_headlines_secrets_ci.py -q`.
6. **Router and timeline-composer pin contract test** **[RA-f]**: register the new headlines/pins route in `test_universe_router.py` and test pin serialisation for LEG_A, LEG_B, BOTH_LEGS and MARKET_MACRO. `pytest api/tests/pair_trading/test_universe_router.py api/tests/pair_trading/test_headlines_routes.py -q` (plan: `test_headline_router.py`, `test_announcement_events.py`, `test_announcement_coverage.py`).
7. **Full pair-trading regression and E2E run**: `COMPARISON_E2E=1 pytest api/tests/pair_trading/ -q` plus `web/e2e/pair-trading-headlines.spec.ts`.

### 5. Owner questions (one short form for PVL)

1. **Site classification (public/commercial vs strictly personal/non-commercial):** will the pair-trading section be public and possibly commercial (ads, subscriptions, paid services), or stay strictly personal and non-commercial? **Recommended:** assume public/potentially commercial ("commercial-safe default"): in Phase 05 activate only the legally clean GO sources and exclude CC BY-NC-SA 4.0 (Binance Vision) and non-commercial-only (DL News, Bithumb) by default, so later monetisation needs no redesign.
2. **Existing api.bybit.com share (§6.9 repackaging / non-commercial)** **[RA-b]:** do you agree to use the existing Bybit share for /v5/announcements/index and /v5/market/instruments-info diffing, strictly limited to short title, timestamp and a direct click-through link to Bybit (no repackaging or resale)? **Recommended:** yes, activate with strict link-out attribution as long as the site sells no paid data feeds (if data is sold directly, pause first and ask for written consent).
3. **Manual browser check for KuCoin and Bitget (OWNER STOP):** do you want to review kucoin.com/legal/terms-of-use (art. 88) and the Bitget API Terms (12560603797947) by hand to add KuCoin (/api/v3/announcements, 10% = 20 rpm) and Bitget (/api/v2|v3/public/annoucements, 10% = 120 rpm), or start without them? **Recommended:** start Phase 05 with the 11 new GO source groups plus Bybit, and keep KuCoin/Bitget at `enabled: false` until you have verified their full ToS in the browser.
4. **Approval of the new free GO hosts (16 host names in 12 audit groups at ~10% shares)** **[RA-a]:** do you approve www.sec.gov/data.sec.gov, www.federalreserve.gov, www.cftc.gov, www.bls.gov, www.ecb.europa.eu, api.gdeltproject.org, rekt.news, github.com, api.github.com, hub.snapshot.org (after a short check for the missing formal ToS) and the 6 status hosts (status.kraken.com, status.coinbase.com, status.solana.com, status.base.org, status.arbitrum.io, status.optimism.io) with the 10% budget shares of Table 1? **Recommended:** yes, full approval for all 16 hosts (together only 22,704 req/day or ~0.26 req/s, EUR 0 cost, high pair-trading value).
5. **Optional OWNER STOP sources (Hyperliquid /info, Binance Vision, DL News RSS, GlobeNewswire, Ethereum Foundation Blog):** include one or more now after a manual ToS check? **Recommended:** off by default in Phase 05; consider only Hyperliquid (meta/spotMeta diff at 30 s) in a small follow-up PR once geo restrictions and terms are checked.
6. **Header and key policy (SEC User-Agent and api.github.com)** **[RA-d]:** which organisation or project name plus contact e-mail may go in the required SEC EDGAR User-Agent (via env var `SEC_EDGAR_USER_AGENT`), and should api.github.com/advisories run keyless (60/hour + free 304) or with a free GitHub PAT (5,000/hour, including the off-Windows DPAPI skip)? **Recommended:** set `SEC_EDGAR_USER_AGENT` via env var (never hard-coded in Git) and start api.github.com/advisories keyless with conditional GET (304), so Phase 05 adds zero API keys and zero DPAPI complexity.
7. **Data retention TTL for headline metadata:** which rolling retention (TTL) for stored metadata pins on historical spread charts? **Recommended:** 90 days rolling retention for metadata-only pins (title, category, assets, timestamps, outbound URL, attribution), with a per-source TTL override in `sources.json` and automatic clean-up.

### Repo alignment notes

The research above is unchanged; these are the conflicts found against `main` `8b406b99` and this plan's rules.

- **[RA-a] budget.py is off-limits.** Research: verify/extend `budget.py` for a shared sec.gov domain key and 10-min Bybit 403 backoff. Repo: this plan says "This phase never edits `budget.py`" and the Exit Gate diff on `budget.py` must be empty. `BACKOFF_S` already gives 403 a 600 s stop; the budget is keyed per host. Resolution within the rules: sec.gov becomes two `budget_shares.json` rows (`www.sec.gov`, `data.sec.gov`) whose shares sum to at most 60 req/min. A shared cross-host pool or a Bybit-specific 403 cooldown beyond `BACKOFF_S` is an owner question only (Q10), not a Phase 05 edit.
- **[RA-b] Bybit share.** Research: 720 req/min "existing". Repo: `budget_shares.json` `api.bybit.com` share = 50 requests / 5 s = 600 req/min, already shared by `bybit-spot`, `bybit-linear` bars, `bybit-activity` and the margin/borrow collector (`supply_borrow_bybit.py`). Announcements get no separate 720 rpm; they draw from the 600 rpm pool unless the owner approves a changed share (Entry Gate, Step I).
- **[RA-c] Poll cadence.** Research: 15 s (exchanges) and 30 s (diffs). Repo: the plan's headline collection is a scheduled one-shot every 5 min (Step K1); the collector runner ticks every 10 s with integer `cadence_s`, but no sub-minute job exists and none is tested. Owner rule: if sub-minute is not supported, use 60 s. Applied reading: every 15 s / 30 s row becomes 60 s at minimum (Q9).
- **[RA-d] DPAPI.** Research steps 5/6 and the Secrets row assume a DPAPI-stored key. Owner rule: no DPAPI for headlines unless the owner picks a GitHub PAT (Q6). Default keyless means test step 5 is dropped.
- **[RA-e] Test paths.** Research uses `tests/pair_trading/...`; the real root is `api/tests/pair_trading/...` (applied in section 4). The plan's own test file names (`test_headline_*.py`, `test_announcement_*.py`) win over the research's names at EXECUTE.
- **[RA-f] Timeline UI.** Research step 8 / test step 6 add "timeline composer pins" (LEG_A/LEG_B/BOTH_LEGS/MARKET_MACRO). Repo: no timeline component exists; the Timeline is Phase 07. Phase 05 delivers data + API only (`/headlines`, `announcement_events`, `announcement_coverage`, side lane); pin drawing and its tests belong to Phase 07. The pin scope labels are not REF 11.4 names (REF uses `coin` / `market-wide` scope).
- **[RA-g] Phase size.** The research's source list is much larger than this plan's Steps E/I scope. Proposed split as an owner question (Q8): 05a = Bybit announcements + 6 status feeds + the pipeline (models, tagging, dedupe, store, API, side lane); 05b = SEC, Fed, CFTC, BLS, ECB, GitHub (releases + advisories), Snapshot, rekt.news, GDELT.

Added owner questions (same form as section 5):

8. **Split Phase 05 into 05a/05b ([RA-g])?** **Recommended:** yes; 05a proves the full pipeline on one existing venue host plus keyless status feeds, 05b adds the new hosts once Q4 is answered.
9. **Poll cadence floor ([RA-c])?** **Recommended:** 60 s minimum for every source (15 s / 30 s rows become 60 s); slower rows keep their research value.
10. **budget.py ([RA-a])?** **Recommended:** no `budget.py` change in Phase 05; sec.gov as two rows <= 60 req/min combined; the existing 600 s 403 backoff is enough for Bybit. A shared cross-host pool only if you explicitly want it later, as its own change request.

### Cited works (entries cited in this supplement)

1. https://github.com/jamiroV-code/psychic-train
2. https://data.coindesk.com/blogs/changes-to-coindesk-data-indices-api-free-tier-access
5. https://cryptouniversity.network/guides/cryptopanic-review-2026-best-crypto-news-aggregator-features-filters-alerts
7. https://cointelegraph.com/terms-and-privacy
10. https://github.com/aws-samples/sample-agentic-news-investigator-bedrock/blob/main/docs/THIRD_PARTY_NOTICES.md
11. https://www.okx.com/help/okx-api-agreement
12. https://apidocs.bithumb.com/v2.1.0
14. https://www.kucoin.com/docs-new/rest/spot-trading/market-data/get-announcements
15. https://www.bitget.com/support/articles/12560603797947
16. https://www.kucoin.com/legal/terms-of-use
18. https://www.bitget.com/legacy-docs/classic/common/notice/Get-All-Notices
19. https://www.bybit.com/common-static/compliance/legal/BYBIT/df1923006718fbba8ba70d7d762b9866.pdf
20. https://rekt.news/termAndConditions
22. https://gdeltproject.org/about.html
23. unknown_url (unresolved in the source; marks the research's own share/assumption arithmetic)
24. https://bybit-exchange.github.io/docs/v5/announcement
29. https://lobehub.com/de/skills/johnnywic-bybit-skills-hub-v5
31. https://bybit-exchange.github.io/docs/v5/rate-limit
32. https://github.com/sieblyio/okx-api/blob/master/docs/endpointFunctionList.md
35. https://github.com/ccxt/ccxt/blob/master/python/ccxt/okx.py
49. https://apidocs.bithumb.com/reference/%EA%B3%B5%EC%A7%80%EC%82%AC%ED%95%AD-%EC%A1%B0%ED%9A%8C
57. https://docs.upbit.com/kr/reference/list-trading-pairs
62. https://ujhin.github.io/upbit-client-docs/
64. https://docs.upbit.com/kr/changelog/open-api-%EC%9D%B4%EC%9A%A9%EC%95%BD%EA%B4%80-%EA%B0%9C%EC%A0%95-%EC%95%88%EB%82%B4-1015-%EC%A0%81%EC%9A%A9-%EC%98%88%EC%A0%95
72. https://developers.binance.com/en/docs/products/spot/rest-api
73. https://developers.binance.com/en/docs/catalog/core-trading-spot-trading/api/rest-api/general
76. https://github.com/binance/binance-public-data/blob/master/TERMS_AND_CONDITIONS.md
77. https://rollout.com/integration-guides/coinbase/api-essentials
78. https://www.coinbase.com/legal/market_data
93. https://www.skillsdirectory.com/skills/galleonlabs-hyperliquid-api-reference
95. https://hyperdash.com/learn/hyperliquid-api-explained
99. https://app.hyperliquid.xyz/terms
102. https://massive.com/compare/massive-vs-finnhub
103. https://docs.treeofalpha.com/websockets/news-history
109. https://www.dlnews.com/rss/
110. https://www.dlnews.com/privacy-standards/
114. https://governance.aave.com/tos
115. https://docs.snapshot.box/tools/api/api-keys
116. https://docs.snapshot.box/tools/api
117. https://ofac.treasury.gov/recent-actions/20241122
118. https://openbenchmarks.com/company-news/gdelt-api
124. https://awesomesecurityfeeds.com/
125. https://edgarscout.com/rss-feed/
130. https://edgarscout.com/edgar-api/
131. https://www.sec.gov/search-filings/edgar-search-assistance/accessing-edgar-data
132. https://feeder.co/discover/0445a182dc/federalreserve-gov-feeds-feeds-htm
134. https://feeder.co/discover/993f49da5b/cftc-gov-rss-rssgp-rssgp-xml-all
135. https://www.bls.gov/help/hlp_rss.htm
137. https://feeder.co/discover/b40a90c4a4/ecb-europa-eu
139. https://status.kraken.com/api
144. https://doers.statuspage.io/api/v2/
147. https://status.arbitrum.io/public-api
154. https://github.com/tangency-labs/solidcraft/issues/9233/linked_closing_reference?reference_location=REPO_PULLS_INDEX
157. https://api-ceilings.github.io/theceiling/github.html
159. https://docs.github.com/rest/security-advisories/global-advisories
160. https://docs.github.com/site-policy/github-terms/github-terms-of-service

## Phase 05a Owner Answers, Contract Changes and Reconciled Steps (09-12-26)

Written by the Phase 05a PVL (Opus), acting as contract owner for CR-P05-1..CR-P05-8. Read-only against `main` `8b406b99`; no source edited, no test run, no network call.

### Owner answers 2026-12-09 (short form Q1-Q10)

| Q | Answer |
|---|---|
| Q1 | Commercial-safe default: exclude non-commercial-only sources (Binance Vision, DL News, Bithumb). |
| Q2 | Bybit: title, time and a link to Bybit only (no repackaging, no body text). |
| Q3 | KuCoin and Bitget stay off (`pending`) until the owner checks their terms by hand. |
| Q4 | Approved now at ~10%: the 6 status hosts (`status.kraken.com`, `status.coinbase.com`, `status.solana.com`, `status.base.org`, `status.arbitrum.io`, `status.optimism.io`). The 05b hosts are approved now but switched on only in 05b: `www.sec.gov` + `data.sec.gov` (two rows, <= 60 req/min combined), `www.federalreserve.gov`, `www.cftc.gov`, `www.bls.gov`, `www.ecb.europa.eu`, `api.gdeltproject.org`, `rekt.news`, `github.com`, `api.github.com`, `hub.snapshot.org`. |
| Q5 | Off: Hyperliquid `/info` diff, Binance Vision, DL News, GlobeNewswire, Ethereum Foundation blog. |
| Q6 | `api.github.com/advisories` keyless (no PAT, no DPAPI). SEC User-Agent: the owner supplied the value; it is set at 05b as Windows user env var `SEC_EDGAR_USER_AGENT`. The value and any e-mail address are never written to the repo, a commit, a prompt or a log. |
| Q7 | 90-day rolling retention of headline metadata. |
| Q8 | Split. **05a now:** Bybit announcements + Bybit instruments-info diff inside the existing shared `api.bybit.com` share (50 requests / 5 s), the 6 status hosts, normaliser / disambiguator (tagging) / clustering (dedupe) / `pair_scope`, no-verdict, metadata only. **05b later:** publishers and the Q4 05b hosts, the side lane UI, accuracy evidence. |
| Q9 | Poll cadence floor 60 s for every source. |
| Q10 | `budget.py` untouched. |

### Contract changes (CR-P05-1..CR-P05-8; written to the REF section 15, the REF sections named, and the registry)

- **CR-P05-1 (REF 6, sources.json).** `bybit-announcements` approved 2026-12-09 (collect, retain, display; `retain_raw` no; `docs_url` `https://bybit-exchange.github.io/docs/v5/announcement`; `stale_after_seconds` 900). New row `bybit-instrument-changes` (family `announcements`, host `api.bybit.com`, approved collect, retain, display, `retain_raw` no, `stale_after_seconds` 2700): the listing/delisting diff of `GET /v5/market/instruments-info` (`category` `spot` and `linear`); Phase 01's `bybit-instruments` row (identity, `display` false) is not widened. Six new rows family `service-status`, approved collect, retain, display, `retain_raw` no, `stale_after_seconds` 900: `status-kraken`, `status-coinbase`, `status-solana`, `status-base` (`GET /api/v2/incidents.json`), `status-arbitrum`, `status-optimism` (`GET /v3/summary.json`). `okx-announcements` rejected (OKX API Agreement 9.4, same ground as `okx-margin` 2026-12-08); `bithumb-announcements` rejected (Q1). `kucoin-announcements`, `bitget-announcements` stay `pending` (Q3). The 05b sources get their rows in 05b (approved hosts, not switched on). `phase` stays `"05"` for every row.
- **CR-P05-2 (REF 9, budget_shares.json).** Six rows, `added_by` `"05"`, `approval_ref` this section, `approved_on` 2026-12-09: each status host `documented_limit` 60, `unit` `requests`, `window_seconds` 60, `share` 6 (Statuspage v2: 1 request/s per IP; Arbitrum/Optimism undocumented, same conservative figure). `api.bybit.com` unchanged (50 / 5 s, shared). Load in 05a: Bybit 1 call / 300 s (announcements) + 2 calls / 900 s (instruments spot + linear, one page each at `limit=1000`) = 0.33 requests/min of a 600/min share; each status host 1 call / 300 s of 6/min.
- **CR-P05-3 (REF 9 last paragraph, REF 11.1 Auto-refresh bullet; supersedes "one-shot script run by the host scheduler" for 05a).** 05a collection runs as collector jobs: one factory line `headlines_jobs.collector_jobs` appended to `collector_jobs.py` (R-4 append form) and `PHASE05A_JOB_FACTORIES` appended to the pin in `test_collector.py`. No new scheduled task, no `deploy/pair-trading/*headlines*` files in 05a. Cadences (Q9 floor 60 s): Bybit announcements 300 s, Bybit instruments 900 s, each status host 300 s, prune daily (`daily_at_s` 600). 05b decides its own runner.
- **CR-P05-4 (REF 11.1).** `HeadlineItem.lane` adds `"service-status"`; new optional source-text field `source_state: str | None` (the status page's own incident status/impact words, verbatim); `HeadlinesResponse` items carry `pair_scope: Literal["long-leg", "short-leg", "both-legs", "market-wide", "unrelated"] | None` (None unless `long` and `short` are given); `HeadlinesResponse` also carries `chart_health: ChartHealth | None = None` (F-2). Status items: `scope` `coin` with the mapped coin for `status-solana` (SOL), `status-arbitrum` (ARB), `status-optimism` (OP) when that coin is in the universe; `market-wide` for `status-kraken`, `status-coinbase`, `status-base` (no token). `event_type` None for status items.
- **CR-P05-5 (REF 11.1, Q7).** Retention: 90 days rolling, metadata only (id, lane, source id/label, title, url, published_at, first_seen_at, tags, story_id, other_source_count, is_roundup, event_type, scope, source_state, structured dates). No `description`/body/summary from Bybit or status pages is ever stored (`summary` is None for every 05a source). Daily prune rewrites month files atomically and drops items with `first_seen_at` older than 90 days; the per-run log keeps the same 90 days. This replaces decision 14's "kept from the first collection day".
- **CR-P05-6 (REF 13, no_verdict.py).** `SOURCE_TEXT_FIELDS |= {("HeadlineItem", "title"), ("HeadlineItem", "summary"), ("HeadlineItem", "source_state"), ("HeadlineTag", "matched_text")}`; `SECTION_MODELS += (HeadlinesResponse,)`; `SEEDED_REQUESTS` += the headlines requests of Step F4 below. `pair_scope`, `event_type`, `scope`, `lane`, the state codes and every reason are checked by the word lists.
- **CR-P05-7 (registry, test pins).** Phase 05a holds, own lines only: `sources.json`, `budget_shares.json`, `collector_jobs.py` + `test_collector.py` pin, `test_sources_gate.py` (`PHASE05A_APPROVED_IDS`, rejected asserts), `test_budget.py::test_committed_share_file_holds_the_owner_approved_rows` (six host entries added; the `added_by == "02"` assertion narrowed to the Phase 02 hosts), `test_universe_router.py` (`PHASE_01_PATHS |= {"/api/pair-trading/headlines"}`), `api/routers/pair_trading/__init__.py`, `seed_e2e_pair_trading.py`, `no_verdict.py`. **Grant needed (PVL-05a-1):** one line in `api/tests/tooling_guards/test_freshness_coverage_guards.py::PAGE_ROUTER_CONTRACTS` for `pair_trading/headlines.py` (`observe_only_sources_files: ("models/pair_trading/headlines.py",)`), as Phase 08 Q4.
- **CR-P05-8 (F-1).** No new `DatasetSpec`: 05a reuses `pair_trading_collector` (observe-only, collector-driven; same precedent as Phase 08 Q3); `dataset_registry.py` and `supervisor_adapters.py` (`_PAIR_TRADING_COLLECTOR_SOURCES`) are not edited, so a stale status page never marks the price collector stale; each 05a source's state shows on the status panel through `sources.status_rows`. Recommendation recorded: a separate `pair_trading_headlines` spec only when 05b adds a UI page/lane that needs `serves_sections`.

### Where 05a shows anything

No UI in 05a (no side lane, no `layout.tsx`, no web file). Visible surfaces: `GET /api/pair-trading/headlines` and the existing status panel (`/section`, `/collection` `sources[]`), where the 8 approved rows appear with their state (`not-collected-yet` -> `ok` / `stale` / `unavailable`) and the two rejected rows as `not-approved`. The preview is these endpoints plus the status panel. The side lane (old Step G), E2E (H2/H4 web half), and accuracy evidence (Step J) move to 05b; AC-10 and AC-11 accuracy are proven in 05b, so Phase 05 is VERIFIED only after 05b; 05a closes as "05a VERIFIED".

### Reconciled ordered TDD steps (05a; replaces Steps A-L and supplement section 4 for 05a)

Mapping of the original steps: A -> A; B -> B (dev sample = Bybit titles); C -> C; D -> D (+ prune); E -> dropped in 05a (publishers, XML: 05b; design decision 12 moves with it); F -> F (+ `pair_scope`, status lane); G -> 05b; H -> H (seed only, no E2E); I -> I (Bybit + status); J -> 05b; K -> K (collector restart, probes, preview; no scheduled task); L -> L. Supplement section 4 items 1-4 and 6 fold into the steps below; item 5 (DPAPI) is dropped (Q6 keyless); "timeline composer pins" are Phase 07 (RA-f). `PT=api/tests/pair_trading`.

0. **Step 0 (05a RESEARCH remainder, docs only, no data endpoint).** 0.1 re-read `sources.py`, `budget.py`, `collector.py`, `collector_jobs.py`, `cache.py` atomic helpers, `supply_borrow_bybit.py` (request order precedent), `no_verdict.py`; 0.3 Bybit announcement doc: params (`locale=en-US`, `type`, `page`, `limit`), `type.key` values -> `event_type` map and venue-wide list; instruments-info fields (`status`, `launchTime`, `deliveryTime`); 0.5 guard scope for JSON fixtures; 0.7 ordinary-word flags for every universe coin from Bybit titles (dev sample) + SPEC B7 cases; 0.8 store layout (below) and staleness thresholds (CR-P05-1). Record baseline. No PAUSE needed unless drift is found.
1. **A - Models** `api/models/pair_trading/headlines.py` (`HeadlineItem`, `HeadlineTag`, `HeadlineCoinState`, `LaneCoverage`, `HeadlinesResponse` incl. `sources`, `generated_at`, `chart_health`, `pair_scope`, `source_state`, lane `service-status`). Test first: `$PT/test_headline_models.py` (validators of A2 + `event_type` only on `exchange-announcement`, `market-wide` only on announcement/status lanes, no score-like field). Gate: `uv run --project api pytest $PT/test_headline_models.py -q`.
2. **B - Disambiguator** `api/data/pair_trading/headline_tag_rules.json` (one row per universe coin, explicit `ordinary_word_*`, fail closed) + `api/analytics/pair_trading/headline_tagging.py`. Test first `$PT/test_headline_tagging.py` (B3 list + `PEPEUSDT`/`PEPE/USDT` pair-symbol forms via `bracketed-ticker`/`case-sensitive-ticker`; LINK, NEAR, GAS, ONE, OP, ARB, SUI ordinary sentences untagged; Chainlink/$LINK/LINKUSDT tagged). Gate: that file.
3. **C - Normaliser + clustering** `api/analytics/pair_trading/headline_dedupe.py` (`canonical_link`, `normalise_title`, `item_id`, `assign_stories`, `is_roundup`; named constants). Test first `$PT/test_headline_dedupe.py` (C2 cases restated for 05a: a Bybit "new listing" notice and the instruments-diff listing of the same coin within the window share one `story_id`, earliest shown, `other_source_count == 1`; status incidents never merge with announcements; tracking parameters collapse). Gate: that file.
4. **D - Store** `api/data/pair_trading/headline_store.py`: `cache.cache_root() / "pair_trading" / "headlines"` (`items-YYYY-MM.json`, `tagging_state.json`, `runs/<source_id>.json`, `instruments/bybit-<category>.json` last symbol snapshot), writes only via `cache._atomic_write_json`; `append`, `read`, `get`, `record_run`, `runs`, `last_collected_at`, `prune(now, keep_days=90)`. Test first `$PT/test_headline_store.py` (module autouse fixture on `isolated_cache`; D2 + prune drops day 91 keeps day 89 and the run log too; interrupted write keeps the old file; no body field on disk). Gate: that file + `--setup-show` isolation check.
5. **I1 - Bybit adapter** `api/data/pair_trading/announcements_bybit.py`: `sources.gated_client` -> `budget.acquire("api.bybit.com", 1, caller=..., timeout_s=...)` (refusal sends nothing) -> request -> `budget.report(...)` in `finally` (403 halts via `BACKOFF_S`); allow-list projection (title, url, dateTimestamp/publishTime, `type.key`, `tags`, start/end timestamps); `description` dropped before anything is written. Instruments diff: first snapshot is **baseline-only** (no listing items; coverage starts there); later runs emit `listing` (new symbol `Trading`, `published_at` = `launchTime`) and `delisting` (status leaves `Trading` or symbol gone); title = the instrument `symbol` verbatim; url = Bybit trade page; `scheduled_for` only from `deliveryTime`. Test first `$PT/test_announcement_bybit.py` (recorded-shape fixtures; no client when not approved; no request on `Refused`; 403/429 reported; unmapped `type.key` -> `other`; fixture with a body text proves it absent on disk; baseline-only first run; opt-in `-m integration` shape pin). Gate: that file.
6. **I2 - Status adapter** `api/data/pair_trading/status_incidents.py`: two shapes (Statuspage `incidents.json`; `/v3/summary.json`), one source id per host, same gate/ledger/report order, allow-list (incident name, status, impact words verbatim -> `source_state`, created/updated times, shortlink/page url). Test first `$PT/test_status_incidents.py` (both shapes; no request without approval/budget; unknown shape -> source `unavailable` with a closed reason, nothing written). Gate: that file.
7. **I3 - Jobs** `api/data/pair_trading/headlines_jobs.py` (`collector_jobs()`: 8 fetch jobs + 1 daily prune; tag with the reviewed rules, cluster, append, `record_run`, `ctx.record_status` with reasons mapped by `sanitize_pair_trading_reason`; one failing source never stops others). Then append one line to `collector_jobs.py` and `PHASE05A_JOB_FACTORIES` to `test_collector.py` (R-4). Test first `$PT/test_headline_jobs.py` (fake clock, injected fetchers: second run adds only new items; one failing host does not stop the run; cadences >= 60 s). Gate: `$PT/test_headline_jobs.py $PT/test_collector.py`.
8. **Config rows** `sources.json` (CR-P05-1), `budget_shares.json` (CR-P05-2), pins in `test_sources_gate.py` and `test_budget.py` (CR-P05-7). Test first: the pins. Gate: `$PT/test_sources_gate.py $PT/test_budget.py`.
9. **F - Analytics + API** `api/analytics/pair_trading/headlines.py` (`feed`, `coin_state` with the three named states, `classify_announcement`, `pair_scope`, `announcement_events`, `announcement_coverage`), `api/routers/pair_trading/headlines.py` (`GET /headlines?coin=&lane=&since=&hide_roundups=&long=&short=`; 404 unknown coin, 422 malformed; store reads only), one import + include in `api/routers/pair_trading/__init__.py`, `PHASE_01_PATHS` line, guard line (PVL-05a-1 grant). Test first `$PT/test_headline_states.py`, `$PT/test_headline_router.py`, `$PT/test_announcement_events.py`, `$PT/test_announcement_coverage.py` (F3 list; `pair_scope` golden cases for long-leg, short-leg, both-legs, market-wide, unrelated; coverage gaps from the run log; baseline-only span). Gate: those files + `$PT/test_universe_router.py`.
10. **F4 - No-verdict** lists per CR-P05-6; seeded requests `("/api/pair-trading/headlines", {})`, `{"coin": "SHIB"}`, `{"lane": "exchange-announcement"}`, `{"lane": "service-status"}`, `{"long": "SHIB", "short": "PEPE"}`. Test: planted word in `title` stays green, in `reason`/enum/`pair_scope` goes red. Gate: `$PT/test_no_verdict_contract.py` + the three existing guards unmodified.
11. **H - Seeder** `api/scripts/pair_trading_seed/headlines.py` (`seed`, `check`: an item per tag rule, a clustered Bybit story, a round-up, each event type, a market-wide row, each status lane source, a title with a listed word, one coin per empty state, each `pair_scope` value) + one call in `seed_e2e_pair_trading.py`. Test first `$PT/test_seed_headlines.py` (`check()` fails when a designed state is removed). Gate: that file.
12. **K - Owner-PC** `api/scripts/pair_trading_probe_headlines.py --cache-root <copy>` (one read-only call per 05a host through the ledger of that cache root: 1 Bybit announcements, 1 Bybit instruments `linear` page, 6 status; prints shape keys, status code, item counts; writes nothing outside the copy). Owner runs it on the PC, then preview (Exit Gate), then after merge + `sync-main.ps1` the owner restarts the Pair collector task (F-5) and checks heartbeat + the 8 rows reaching `ok`.
13. **L - Close**: full gates once (Validate Contract below); proposed `all-data-sources.md` text handed to Main.

### Phase 05a PVL check (against `main` `8b406b99`)

| Check | Result |
|---|---|
| Steps concrete, real paths | PASS after this reconciliation (paths above verified against `main`; new files do not exist yet). |
| F-1 registry | PASS: reuse `pair_trading_collector` (CR-P05-8); router needs the guard line (PVL-05a-1). |
| F-2 health | PASS: `HeadlinesResponse.chart_health`, `sources`, `generated_at`; no chart container in 05a. |
| F-3 storage | PASS: `cache.cache_root()`, `_atomic_write_json` only; Exit Gate greps for `CACHE_ROOT`, `os.replace(` in new files. |
| F-4 telemetry | PASS: `_status/<source>.json` via `record_status`; `_budget/<host>.json` unchanged schema; reasons via `sanitize_pair_trading_reason`. |
| F-5 runtime | PASS: collector jobs + R-4 append; owner restart step 12; every venue/status call through `budget.acquire/report`. |
| F-6 data root | PASS: no launcher change; live root unchanged. |
| F-7 web | N/A in 05a (no web edit; Exit Gate asserts empty `web/` diff). |
| F-8 owner rules | PASS: free, keyless, metadata only, targeted tests per step, full gates once. |
| Budget path | PASS: `budget.py` untouched (Q10); shares via rows; `test_budget.py` pin by transfer (CR-P05-7). |
| No-verdict incl. titles | PASS: title/summary/matched_text/source_state source-text; computed fields checked (CR-P05-6). |
| Metadata only + 90-day prune | PASS: CR-P05-5, step 4 tests. |
| Named missing states | PASS: per coin `no-headlines-in-period` / `cannot-be-collected` / `source-unavailable`; per source `not-approved` / `not-collected-yet` / `unavailable` / `stale`; instruments `baseline-only` span. |
| Collector restart owner step | PASS: step 12. |
| Owner-PC probes | PASS: step 12, 8 calls total. |
| Preview | PASS: API + status panel on a data copy (Exit Gate). |

## Validate Contract (Phase 05a, 09-12-26)

Independent PVL (Opus) against `main` `8b406b99` on branch `claude/pair-trading-p05-headlines` (PR #275). Scope: Phase 05a only (owner Q8). The earlier `## Validate Contract` placeholder covers nothing; 05b gets its own contract.

**Ordered gates** (`PT=api/tests/pair_trading`; run in the worktree, never in the live checkout):

1. Targeted (per step, test-first, each green before the next): `uv run --project api pytest $PT/test_headline_models.py $PT/test_headline_tagging.py $PT/test_headline_dedupe.py $PT/test_headline_store.py $PT/test_announcement_bybit.py $PT/test_status_incidents.py $PT/test_headline_jobs.py $PT/test_headline_states.py $PT/test_headline_router.py $PT/test_announcement_events.py $PT/test_announcement_coverage.py $PT/test_seed_headlines.py -q` — all passed; zero network (`-m "not integration"` default).
2. Guards + no-verdict + pins: `uv run --project api pytest api/tests/tooling_guards/test_freshness_coverage_guards.py $PT/test_no_verdict_contract.py $PT/test_sources_gate.py $PT/test_budget.py $PT/test_collector.py $PT/test_universe_router.py -q` — all passed.
3. Package: `uv run --project api pytest $PT -q` — no failure beyond baseline.
4. Full API once at EVL: `UV_FROZEN=1 uv run --project api pytest api/ -q` — no failure beyond the 2 pre-existing failures of the baseline.
5. `pnpm --filter web test` — no failure beyond baseline (regression only; 05a edits no web file).
6. `pnpm --filter web exec tsc --noEmit --incremental false` — exit 0.
7. `cd web && pnpm build:islands` — exit 0.
8. `cd web && pnpm exec next build` — exit 0.
9. E2E: not required (no UI in 05a). Regression only if `git diff --stat origin/main -- web` is non-empty, which is itself a failure: `cd web && COMPARISON_E2E=1 SCREENER_REFRESH_WORKER=0 pnpm test:e2e -- pair-trading-screen pair-trading-pair pairs`.
10. Diff checks: `git diff origin/main -- api/data/pair_trading/budget.py api/data/pair_trading/collector.py api/data/dataset_registry.py api/data/supervisor_adapters.py web .github deploy` empty; `collector_jobs.py`, `test_collector.py`, `test_sources_gate.py`, `test_budget.py`, `test_universe_router.py`, `__init__.py`, `seed_e2e_pair_trading.py`, `no_verdict.py`, `test_freshness_coverage_guards.py` additions-only except the one narrowed `added_by` assert in `test_budget.py`; `rg -n "CACHE_ROOT|os\.replace\(|\.to_parquet\(" ` over the new 05a files empty; `git ls-files cache` empty; `rg -i "SEC_EDGAR_USER_AGENT=|@" ` over the diff shows no User-Agent value or e-mail.
11. Owner-PC (Hybrid, after gates 1-8): probe `uv run --project api python -m api.scripts.pair_trading_probe_headlines --cache-root <data copy>` (8 read-only calls); preview on the data copy: API `uvicorn` on `100.112.66.11:8150`, web on `100.112.66.11:3150`, env `SCREENER_REFRESH_WORKER=0`, `PAIR_TRADING_COLLECTOR=0`, `SCREENER_CACHE_ROOT=<copy>`; check `GET /api/pair-trading/headlines`, `?lane=exchange-announcement`, `?lane=service-status`, `?long=..&short=..` (pair_scope), and the status panel rows. After merge: `sync-main.ps1`, owner restarts the Pair collector, heartbeat ok, 8 rows reach `ok` within 15 min.

**Baseline (last measured):** `api/tests/pair_trading` 1161 passed / 1 skipped; vitest 963 passed in 101 files; tooling guards and tsc/islands/next build rc 0 at Phase 08 EVL; full pytest on `f1512e4c` 7106 / 34 / 13 / 2 pre-existing failures (outside Pair Trading). EXECUTE re-records the baseline on its base before step 1.

**Findings:**

- PVL-05a-1 (CONDITION, owner grant): the new router `pair_trading/headlines.py` fails `test_freshness_coverage_guards.py::find_unregistered_page_routers` unless one `PAGE_ROUTER_CONTRACTS` line is added; that guard is not in any Phase 05 registry row. Request: grant that one line (Phase 08 Q4 precedent).
- PVL-05a-2 (fixed in plan): supplement section 2 row 1 said `sources.json` has no announcement rows; `main` has five `pending` Phase 05 rows (`bybit-`, `okx-`, `kucoin-`, `bitget-`, `bithumb-announcements`, OKX on `www.okx.com`). CR-P05-1 sets each.
- PVL-05a-3 (fixed in plan): `test_budget.py` pins the exact host set and `added_by == "02"`; adding status rows breaks it. CR-P05-7 hands the pin to 05a by transfer.
- PVL-05a-4 (fixed in plan): `test_sources_gate.py` pins approved ids per phase; 05a adds `PHASE05A_APPROVED_IDS` and the two rejected asserts.
- PVL-05a-5 (fixed in plan): research Bybit share 720 rpm vs real 600 rpm (50 / 5 s); 05a load 0.33 rpm.
- PVL-05a-6 (fixed in plan): runner changed from a scheduled one-shot to collector jobs (CR-P05-3); Step K1 deploy files and the task registration hard stop leave 05a; the collector restart replaces them.
- PVL-05a-7 (risk, handled): status endpoint shapes are FROM-RESEARCH (Arbitrum/Optimism `/v3/summary.json`, limits undocumented). Step 12 probes pin real shapes; a host whose shape differs from its fixture is not switched on (stop-and-ask, row stays approved but job reports `source_unavailable`).
- PVL-05a-8 (fixed in plan): first instruments snapshot is baseline-only, otherwise every live symbol would read as a listing.
- PVL-05a-9 (note): the probe on a data copy uses that copy's ledger, not the live collector's; 8 calls total, inside every share.
- PVL-05a-10 (scope): no UI; AC-10, AC-11 accuracy and the E2E spec are 05b. Phase 05 stays open after 05a.
- PVL-05a-11 (note): JSON only in 05a; the untrusted-XML rule (decision 12) and parser question (0.4) move to 05b.

- Fix cycle 1 (09-12-26, owner answers): PVL-05a-1 granted (one `PAGE_ROUTER_CONTRACTS` line in `test_freshness_coverage_guards.py`); Phase 05's own lines in `test_budget.py` (host set) and `test_sources_gate.py` (approved IDs) granted by transfer; 05a confirmed without UI (preview = `/api/pair-trading/headlines` + existing status panel on a data copy); owner-PC probes (8 read-only calls through the ledger) delegated to Main during EXECUTE, a status host whose format does not match stays disabled.

Gate: PASS

## EVL + Review (Phase 05a, 09-12-26)

Independent EVL + review (Opus) of execute commits `3327bd22..c67043fc` plus the EVL fixes `9d7970d9`, `29238502`, `32cbe33d`, on branch `claude/pair-trading-p05-headlines` (PR #275). No network from tests; worktree only.

**Owner-PC probes (Main, 2026-12-09, data copy, exit ok):** `bybit-announcements` 200 ok, 20 records; `bybit-instrument-changes` linear 200 ok, 955 records (limit 1000, one page); `status-kraken`, `status-coinbase`, `status-base` 200 ok, 50 each; `status-solana` 200 ok, 30; `status-arbitrum` 200 `format_ok: false` (body keys `generalNotices`, `page`); `status-optimism` 200 `format_ok: false` (body key `page`). Per the owner rule (PVL-05a-7) Arbitrum and Optimism stay off; owner informed.

**Gates:**

- G1 targeted: 130 passed (pre-fix); new and changed files re-run green after each fix.
- G2 guards + no-verdict + pins: 161 passed (pre-fix).
- G3 package (post-fix, with the tooling guard file): 1334 passed, 1 skipped, 9 deselected, 0 failed.
- G4 full API: PR CI `api — pytest` success on `c67043fc`; CI on the final head is checked before merge.
- G5 vitest 963 passed / 101 files; G6 tsc rc 0; G7 islands rc 0; G8 next build rc 0.
- G10: `budget.py`, `collector.py`, `dataset_registry.py`, `supervisor_adapters.py`, `web`, `.github`, `deploy` diff empty; pin files additions-only except the granted `test_budget.py` lines and the `test_collector.py` job-list line (the one pinned list extended by `PHASE05A_JOB_FACTORIES`; same pattern as Phases 04/06/08); `CACHE_ROOT` hits are only the probe's `SCREENER_CACHE_ROOT` env handling (sets the data copy before imports; no constant), no `os.replace`/`to_parquet`; `git ls-files cache` empty; no User-Agent value, e-mail, DPAPI or CoinGecko call in code (plan text only); LF only; writes via `cache._atomic_write_json` under `cache.cache_root()`.

**Findings and fixes:**

- EVL-05a-1 (Medium, fixed `9d7970d9`): instruments read one page only; linear holds 955 of 1000, so growth past the cap would make `complete=False` permanent and delistings silently unseen. Now `fetch_instruments` follows `nextPageCursor` up to `INSTRUMENTS_MAX_PAGES = 3` (each page gated and budgeted; 6 requests per 15 min worst case, inside the Bybit share), and a category still incomplete after the cap makes the run report `source_unavailable` on the status panel (snapshot still merged, no false delisting). Tests: cursor follow, page cap, failed later page, job-level visible failure.
- EVL-05a-2 (Medium, fixed `9d7970d9`): Arbitrum/Optimism would have spent one call each and then relied on a cache marker. Now `headlines_jobs.FORMAT_DISABLED = {status-arbitrum, status-optimism}`: no request, no exception, status `source_unavailable` with a notice every run. The `sources.json` rows stay `approved` (owner Q-grant; PVL-05a-7 "row stays approved, job reports `source_unavailable`"); they do not read as healthy anywhere.
- EVL-05a-3 (Low, fixed `29238502`, CR-P05-9): `HeadlineItem.url` (the venue's own link and slug) was a computed field for the no-verdict gate, so a slug such as `...-top-pick-...` on live data would turn the gate red. `url` is now `source_text` (REF 13 list + model marker); `story_id` kept as the planted computed-field check. Bybit `source_tags` are not a response field (used only for tagging; `matched_text` already source text).
- EVL-05a-4 (Low, accepted): the runtime format-failure marker `headlines/disabled/<id>.json` (under `cache_root`, atomic, F-3/F-4 compliant) latches a host off after one bad body; the panel shows `source_unavailable`, not the latch itself. Clearing it means deleting that file. Owner may ask for an expiry in 05b.
- Executor deviations reviewed: `test_budget.py`/`test_collector.py`/`test_sources_gate.py`/`test_universe_router.py` edits are pin extensions granted by transfer (CR-P05-7), no assertion weakened (the narrowed `added_by` assert gains an equal-strength assert for the 05a rows); `pair_scope` tagged-leg-first and earliest-of-cluster lead match the module contract (event window 7 days, title window 48 h; no 6 h window exists in the contract).

**Mutation testing (29 mutants over tagging, clustering, pair_scope, diff/baseline, merge, paging, format checks, gate, budget, prune, jobs):** first pass 23 killed, 5 survived, 1 not applied (pattern twice). Survivors: event window, title window, single-coin rule, lane rule, one bad instrument row; plus `gate-permits` (equivalent: `sources.gated_client` repeats the check, test asserts no client and no budget). Tests added in `32cbe33d`; re-run: all 5 killed.

EVL: PASS

## Phase 05b Plan Supplement (09-12-26)

Written by the 05b planner (Opus) on branch `claude/pair-trading-p05b` from `main` `916f1a58` (05a merged). Process file only: no source edited, no test run, no API endpoint called. The owner research ("Pair Trading Headlines Architecture", supplement 09-12-26 above, citation numbers `[n]`) is reused, not redone. Rows whose research citation is a third-party page, or which the research marked as an assumption, were checked on the host's own public docs or terms page on 09-12-26 and are marked **[verified 09-12-26]** with the page; anything still open is marked **[unverified: probe]** and is settled by the one read-only probe per host (section 9). Owner decisions already recorded (09-12-26): commercial-safe; the 05b hosts below approved (collect, retain, display), keyless, poll >= 60 s, `budget.py` untouched, 90-day rolling retention; off: KuCoin, Bitget, Hyperliquid, Binance Vision, DL News, GlobeNewswire, EF blog. `SEC_EDGAR_USER_AGENT` is read from the Windows user environment only; its value and any e-mail address are never written to the repo, a commit, a prompt, a fixture or a log.

### 1. Per-host endpoint, format and terms

| Host (budget row) | 05b source id(s) | Endpoint(s) | Format | Terms (display / retention) | Check |
|---|---|---|---|---|---|
| `www.sec.gov` | `sec-press`, `sec-filings` | `GET /news/pressreleases.rss` [125]; `GET /cgi-bin/browse-edgar?action=getcurrent&type=8-K&output=atom` and `type=S-1` [125] | RSS 2.0; Atom | US Gov public domain [10]. Fair access: **max 10 requests/s**, declared `User-Agent` (company name + admin contact) required, no unbounded crawling [131] | Rate + UA **[verified 09-12-26: sec.gov "Accessing EDGAR Data"]**; feed paths **[unverified: probe]** (research source [125] is third-party; sec.gov pages answer 403 to a generic client, so the probe runs with the env UA) |
| `data.sec.gov` | `sec-submissions` | `GET /submissions/CIK##########.json` [131] | JSON | as above; same 10 req/s pool shared with www.sec.gov [130] | JSON API on data.sec.gov **[verified 09-12-26: same page, "Data APIs"]**; CIK list is owner question Q-B10 |
| `www.federalreserve.gov` | `fed-press`, `fed-speeches` | `GET /feeds/press_all.xml`, `GET /feeds/speeches.xml` [132] (`press_monetary.xml` is a subset of `press_all.xml`: not fetched) | RSS 2.0 | "Unless otherwise indicated, information on Board's website is in the public domain and may be copied and distributed without permission. Please cite to the Board as the source." | Feed list **[verified 09-12-26: federalreserve.gov/feeds/feeds.htm]**; terms **[verified 09-12-26: federalreserve.gov/disclaimer.htm]**; limit undocumented (research assumption 1 req/s [23]) |
| `www.cftc.gov` | `cftc-press` | `GET /RSS/RSSGP/rssgp.xml`, `/RSS/RSSST/rssst.xml` [134] | RSS 2.0 | US Gov public domain | **Blocker found [verified 09-12-26: cftc.gov/RSS/index.htm]:** "As of October 2026, the CFTC has temporarily disabled all RSS feeds ... will be re-enabled at a later date." Owner question Q-B1 |
| `www.bls.gov` | `bls-latest` | `GET /feed/bls_latest.rss` [135] | RSS 2.0 | US Gov public domain | Feed path from the official help page [135]; that page answered "Access Denied" to a generic client on 09-12-26 (BLS screens undeclared automated clients) **[unverified: probe with a declared UA]**; owner question Q-B2 |
| `www.ecb.europa.eu` | `ecb-press` | `GET /rss/press.html` [137] (press releases, speeches, interviews) | RSS 2.0 served under `.html` **[unverified: probe]** | Free use "subject to ... it must appear accurately and the ECB must be cited as the source"; sold documents must tell buyers the information is free on the ECB site; links must open in the full window (no framing); named-author papers excluded | Feed list **[verified 09-12-26: ecb.europa.eu/home/html/rss.en.html]**; terms **[verified 09-12-26: ecb.europa.eu/services/disclaimer]** |
| `api.gdeltproject.org` | `gdelt-crypto` | `GET /api/v2/doc/doc?query=<Q-B5>&mode=artlist&format=json&maxrecords=75&timespan=15min&sort=datedesc` [118] | JSON (`articles[]`: `url`, `title`, `seendate`, `domain`, `language`, `sourcecountry`) **[unverified: probe]** | "available for unlimited and unrestricted use for any academic, commercial, or governmental use of any kind without fee"; redistribution "must include a citation to the GDELT Project and a link to" gdeltproject.org | Terms **[verified 09-12-26: gdeltproject.org/about.html, Terms of Use]**; limit: no documented figure [23]; the API's own throttle text ("one request every 5 seconds") is **[unverified: probe]**. Titles are third-party publisher headlines: title + link only (CR-P05-13) |
| `rekt.news` | `rekt-news` | `GET /rss/feed.xml` [124] | RSS 2.0 | Copyright reproduction ban "does not apply to RSS feeds provided by Rekt News"; marks and logos need written permission (no logo) | Terms **[verified 09-12-26: rekt.news/termAndConditions]**; feed path from third-party [124] **[unverified: probe]** |
| `github.com` | `github-releases` | `GET /{owner}/{repo}/releases.atom` [154] per repo of Q-B3 | Atom | Public release metadata + outbound link (title, tag, time); release body not stored | Path is GitHub's public web feed; research source [154] is indirect **[unverified: probe]**; no documented web-feed limit (research assumption [23]) |
| `api.github.com` | `github-advisories` | `GET /advisories?type=reviewed&sort=published&direction=desc&per_page=50` [159] | JSON (`ghsa_id`, `summary`, `html_url`, `published_at`, `severity`, `vulnerabilities[].package`) | GitHub ToS §H [160]; `severity` is a source-supplied rating: dropped before storage (AC-11 "no importance mark, including one supplied by a source") | Unauthenticated **60 requests/hour per IP**; 403/429 on excess, honour `retry-after` / `x-ratelimit-reset`, "continuing ... may result in the banning of your integration" **[verified 09-12-26: docs.github.com rate-limits-for-the-rest-api]** |
| `hub.snapshot.org` | `snapshot-governance` (existing row, `phase` "07", pending) | `POST /graphql` `proposals(first: 50, where: {space_in: [<Q-B4>]}, orderBy: "created", orderDirection: desc) { id title space { id } created start end state link }` [116] | JSON (GraphQL) | No formal ToS page found [116]; title + proposal link only | **No API key: 100 requests/minute**; key: 200,000/month **[verified 09-12-26: docs.snapshot.box/tools/api/api-keys]** |
| `status.arbitrum.io`, `status.optimism.io` (05a rows) | `status-arbitrum`, `status-optimism` | `GET /v3/summary.json` [147] | JSON, real top-level keys `generalNotices`, `page` / `page` (05a probe) | unchanged (05a) | Real shape differs from the research shape: Q-B7 |

### 2. XML parsing safety (decision 12, untrusted XML)

Every XML body (SEC, Fed, CFTC, BLS, ECB, rekt.news, GitHub releases) is untrusted input. Rule, in this order, inside one new pure module `api/data/pair_trading/headlines_xml.py` (no network, no I/O):

1. **Size cap before reading:** the adapter reads the body through `httpx` streaming and stops at `MAX_FEED_BYTES = 2_000_000` (named constant); a longer body is rejected as `source_unavailable` with closed reason `feed-too-large`, nothing written. `Content-Length` above the cap rejects without reading.
2. **Reject before parse:** the raw bytes (after an optional UTF-8 BOM) are searched case-insensitively for `<!DOCTYPE` and `<!ENTITY`; any hit rejects the body (`feed-has-doctype`), so no entity, external entity, DTD or parameter entity reaches a parser. Valid RSS 2.0 and Atom need no DOCTYPE.
3. **Parser: standard library `xml.etree.ElementTree.fromstring` (expat).** No new dependency: `api/pyproject.toml` has no XML parser; `lxml` is in `api/uv.lock` only as a transitive dependency of `pytrends` (not a direct dependency, and it resolves entities by default: not used); `defusedxml` and `feedparser` are not in the lock. The venv runs Python 3.12.14 with expat 2.8.3 (2.4.1+ carries expat's own billion-laughs and amplification protection), and step 2 removes entity declarations before expat sees them. Adding `defusedxml` would be a stop-and-ask (not recommended; Q-B12 not needed unless the owner wants it).
4. **Allow-list projection:** RSS `channel/item/{title, link, pubDate, guid, category}`; Atom (`http://www.w3.org/2005/Atom`) `entry/{title, link[@rel="alternate" or no rel]/@href, published, updated, id, category/@term}`. Everything else (description, content, summary, media, any score or rating element) is dropped before anything is written. `category` values go to `source_tags` for tagging only (05a rule), never into the response.
5. **Malformed or unknown shape** (`ParseError`, no `rss/channel` and no Atom `feed`) -> `source_unavailable`, closed reason `feed-format`, nothing written; the host's runtime disabled marker follows Q-B6.
6. Text fields: whitespace-normalised, markup removed, title capped at 300 characters; times parsed RFC 822 (RSS) / RFC 3339 (Atom) to UTC; an unparseable time drops that item, not the feed.

### 3. Step-to-code map onto the 05a modules

| 05b part | 05a module (main `916f1a58`) | 05b change |
|---|---|---|
| Lanes | `api/models/pair_trading/headlines.py` (`HeadlineItem.lane` = `publisher` / `exchange-announcement` / `service-status`) | add `official` and `protocol` (CR-P05-10); additive only (Phase 07 compatibility rule) |
| XML feeds | none (05a JSON only) | new `api/data/pair_trading/headlines_xml.py` (section 2) and `api/data/pair_trading/headlines_feeds.py` (gate -> `budget.acquire` -> request -> `budget.report` in `finally`, same order as `announcements_bybit.py`; UA header for SEC/BLS from env, never logged; conditional GET with stored `ETag` / `Last-Modified`, a 304 parses nothing) |
| JSON sources | `status_incidents.py` (shape table `SHAPES`) as the pattern | new `api/data/pair_trading/headlines_json.py`: GDELT artlist, GitHub advisories, Snapshot GraphQL, SEC submissions; one shape function each, allow-list, unknown shape -> `feed-format` |
| Status v3 fix | `status_incidents.py` `_summary_v3`, `headlines_jobs.FORMAT_DISABLED` | per Q-B7: new shape from the probe-captured keys, remove the two ids from `FORMAT_DISABLED` |
| Disabled marker | `headline_store.disabled(sid)`, `headlines/disabled/<id>.json` | per Q-B6: marker carries `disabled_at`; expires after `DISABLED_RETRY_S = 86400` (one retry request a day) |
| Tagging | `headline_tagging.py`, `headline_tag_rules.json` (`proposed`) | no code change; `source_tags` rows for repo -> coin (GitHub) and space -> coin (Snapshot); owner review -> `status: reviewed` (section 6) |
| Clustering | `headline_dedupe.py` | publisher-lane cross-source story (GDELT + rekt.news) now real; official/protocol lanes never merge with other lanes |
| Jobs | `headlines_jobs.py` (`CADENCE_S`, `collector_jobs()` already registered via `PHASE05A_JOB_FACTORIES`) | new fetch jobs per 05b source; no `collector_jobs.py` edit needed |
| Analytics/API | `api/analytics/pair_trading/headlines.py`, `api/routers/pair_trading/headlines.py` | `lane` filter accepts the new values; `coin_state` covers them; official items with no tagged coin get `scope = market-wide` (CR-P05-10); `announcement_events` unchanged (exchange-announcement only) |
| Seed | `api/scripts/pair_trading_seed/headlines.py` | items for each new lane; guarded `append_new_item()` for the E2E refresh |
| Probe | `api/scripts/pair_trading_probe_headlines.py` | add the 05b hosts (section 9) |
| Accuracy | none | new `api/scripts/pair_trading_headline_accuracy.py`, `fixtures/headlines/accuracy/**` |
| Web (AC-10) | none (05a no UI) | `web/lib/types/pair-trading/headlines.ts`, `web/lib/api/pair-trading/headlines.ts`, `web/components/pair-trading/headlines/**`, mount in `layout.tsx` |

### 4. Ordered TDD steps (05b; `PT=api/tests/pair_trading`; each test file red first, then green; targeted runs only per step)

F-rules: F-1 registry, F-2 chart health, F-3 storage (`cache.cache_root()`, atomic writes), F-4 telemetry (`_status`, `_budget`, closed reasons), F-5 runtime (collector jobs, `budget.acquire/report`, owner restart), F-6 data root, F-7 web (`<ChartStatus />`, tokens), F-8 owner rules (free, keyless, targeted tests, full gates once).

0. **Step 0 (05b RESEARCH remainder, docs only).** Ingest Main's probe output (section 9) into recorded-shape fixtures (shape keys only, synthetic titles; no UA value); confirm `@playwright/test` (`^1.48.0`) `page.clock` for the refresh scenario; confirm the guard scan scope for XML fixtures under `fixtures/headlines/` (05a 0.5 covered JSON). Record the baseline on the base commit. F-8.
1. **Models (CR-P05-10).** `api/models/pair_trading/headlines.py`. Test first `$PT/test_headline_models.py`: new lanes accepted; `event_type` still only on `exchange-announcement`; `market-wide` allowed on `official`; no score/severity field. Gate: that file. F-2, F-8.
2. **XML safety.** `api/data/pair_trading/headlines_xml.py`. Test first `$PT/test_headline_xml.py`: RSS and Atom allow-list; DOCTYPE, ENTITY, billion-laughs and external-entity bodies rejected before parse; oversize rejected; unknown elements and a planted `<score>` dropped; bad time drops one item; malformed -> `feed-format`. Gate: that file. F-4, F-8.
3. **XML adapters.** `api/data/pair_trading/headlines_feeds.py` (sec-press, sec-filings, fed-press, fed-speeches, cftc-press, bls-latest, ecb-press, rekt-news, github-releases). Test first `$PT/test_headline_feeds.py`: no client for a pending/unapproved source; refusal by `budget.acquire` sends nothing; `budget.report` in `finally`; 304 parses nothing and keeps validators; 403/429 reported (`BACKOFF_S`); SEC/BLS request carries the UA read from env, a missing env var -> `source_unavailable` reason `user-agent-missing` and no request; the UA value never appears in status, logs or stored files (assert on `caplog` and the cache tree). Gate: that file. F-3, F-4, F-5.
4. **JSON adapters.** `api/data/pair_trading/headlines_json.py` (gdelt-crypto, github-advisories, snapshot-governance, sec-submissions). Test first `$PT/test_headline_json_sources.py`: recorded shapes; `severity` and any score dropped before storage; Snapshot query built from the reviewed space list only; GitHub `retry-after` honoured by reporting it; unknown shape -> `feed-format`. Gate: that file. F-4, F-5.
5. **Status v3 shape (Q-B7).** `status_incidents.py`, `headlines_jobs.FORMAT_DISABLED`. Test first `$PT/test_status_incidents.py`: the probe-captured key set parses; the old research shape no longer assumed. Gate: that file. F-4.
6. **Store: disabled-marker expiry + validators (Q-B6).** `headline_store.py`. Test first `$PT/test_headline_store.py`: marker older than 24 h -> one retry allowed; fresh marker blocks; validators stored atomically under `cache_root`. Gate: that file + `--setup-show` isolation. F-3.
7. **Tagging and clustering data.** `headline_tag_rules.json` (`source_tags` for repos and spaces), `headline_dedupe.py` constants unchanged unless the sample says otherwise. Test first `$PT/test_headline_tagging.py`, `$PT/test_headline_dedupe.py`: repo/space source tag tags its coin; GDELT + rekt.news same story -> one `story_id`, earliest shown; official never merges with publisher. Gate: those files.
8. **Jobs.** `headlines_jobs.py`: one job per 05b source at the section 8 cadences (>= 60 s; 300-1800 s), one failing source never stops others. Test first `$PT/test_headline_jobs.py` (+ `$PT/test_collector.py` unchanged pin still green). Gate: both. F-5.
9. **Config rows (CR-P05-11, CR-P05-12).** `sources.json` (new rows; `snapshot-governance` transferred from 07, Q-grant), `budget_shares.json` (section 8 rows, `added_by` "05"). Pins by transfer: `$PT/test_sources_gate.py` (`PHASE05B_APPROVED_IDS`), `$PT/test_budget.py` (host set + sec.gov rows sum <= 60/min). Gate: those files. F-1, F-5, F-8.
10. **Analytics + API.** `api/analytics/pair_trading/headlines.py`, `api/routers/pair_trading/headlines.py`. Test first `$PT/test_headline_states.py`, `$PT/test_headline_router.py`, `$PT/test_announcement_events.py` (official/protocol items yield no event record), `$PT/test_announcement_coverage.py`. Gate: those files. F-2.
11. **No-verdict.** `api/tests/pair_trading/no_verdict.py` seeded requests `{"lane": "official"}`, `{"lane": "protocol"}`, `{"lane": "publisher"}`. Gate: `$PT/test_no_verdict_contract.py` + the three existing guards unmodified. F-2.
12. **Seeder.** `api/scripts/pair_trading_seed/headlines.py` (each lane, a three-source publisher story, a round-up, one coin per empty state; `append_new_item()` guarded by `COMPARISON_E2E=1` and the E2E cache root). Test first `$PT/test_seed_headlines.py`. Gate: that file. F-3, F-6.
13. **Web types + client + components.** `web/lib/types/pair-trading/headlines.ts`, `web/lib/api/pair-trading/headlines.ts`, `web/components/pair-trading/headlines/{HeadlinesLane,HeadlineList,RefreshControl,CoinStatePhrase}.tsx`. Vitest first under `web/components/pair-trading/headlines/__tests__/` (section 5). Gate: `pnpm --filter web test -- headlines`. F-2, F-7.
14. **Mount + styles.** `web/app/pair-trading/layout.tsx` (one mount, by transfer), styles appended to `web/app/pair-trading/pair-trading.css` (grant, Phase 03 holder). Gate: `pnpm --filter web exec tsc --noEmit --incremental false`, `cd web && pnpm build:islands`. F-7.
15. **E2E.** `web/e2e/pair-trading-headlines.spec.ts`. Gate: `cd web && COMPARISON_E2E=1 SCREENER_REFRESH_WORKER=0 pnpm test:e2e -- pair-trading-headlines` (section 5). F-7.
16. **Accuracy (AC-11).** Section 6 procedure; `api/scripts/pair_trading_headline_accuracy.py`; test first `$PT/test_headline_accuracy.py`. Gate: that file. F-8.
17. **Owner-PC.** Probe on a data copy (section 9, run by Main), preview (section 10), merge, `sync-main.ps1`, owner restarts the Pair collector (F-5) **and** `mysite-api` (owner-approved; backlog `api-restart-after-merge_NOTE_09-12-26.md`), checks each 05b row reaches `ok` (or its approved `source_unavailable` with notice). F-5, F-6.
18. **Close.** Full gates once (the 05b validate-contract lists them); proposed `all-data-sources.md` text handed to Main.

### 5. AC-10 refresh UI and E2E (smallest UI)

- **Where:** one `<HeadlinesLane />` in `web/app/pair-trading/layout.tsx`, after `{children}` inside `UniverseProvider` (reads the leg selection); a `<details open>` block so a narrow screen collapses it. No page, no tab, `views.ts` and `SectionNav.tsx` untouched.
- **Content:** one named list per lane that has an approved source (Exchange announcements, Official, Publishers, Protocol, Service status); each item: source label, time, title (in a `data-source-text` element), outbound link (full window, no framing: ECB rule), tagged coins with the rule shown, "also reported by N other sources", neutral `event_type`, "market-wide" marker; "all coins / my two legs" filter (`pair_scope`); hide round-ups; the per-coin state phrase when a list is empty. Attribution line naming GDELT (with link), the Fed Board, the ECB and the other sources (terms in section 1).
- **Refresh:** default 300 s; choices 60, 120, 300, 600, 900 s in `localStorage` key `pt-headlines-refresh-s` (not the URL); shows "Updated <time>" (last successful poll) and "Collected <time>" (`last_collected_at`) separately; a failed poll keeps the data and shows the failure.
- **ChartStatus (F-2/F-7):** each list header mounts `<ChartStatus health={data.chart_health} source=... fetchedAt=... testId="pt-headlines-status-<lane>" />`.
- **Paper/Dusk tokens:** `--ink-*` text, `--sh-rule*` rules, `--control-rule` controls, `--sp-*` / `--fs-*` spacing and type, scoped under `.pt-section`; no colour literal; colour never carries a verdict.
- **Vitest:** fake timers (new item after one interval; interval change applies on the next tick; choice survives reload); three state phrases; dedupe count; round-up hide; failed poll keeps data; copy check (no listed word outside `data-source-text`).
- **E2E (`COMPARISON_E2E=1`):** lane visible on `/pair-trading` and `/pair-trading/pair`; with `page.clock`, `append_new_item()` run from the spec against the E2E cache root, the new item appears after one interval without reload (no browser-side API mock); interval change; last-update time; three states; one story with its count; round-ups hidden; lanes named separately; no sentiment/importance mark. `pairs.spec.ts` and earlier Pair Trading specs unmodified.

### 6. AC-11 accuracy sample procedure

1. **Rules review (owner):** the planner produces a one-page table from `headline_tag_rules.json` (status `proposed`): every universe coin with `ordinary_word_ticker` / `ordinary_word_name` true, its supporting phrases, and every coin with no rule able to fire. The owner confirms or corrects; the file becomes `status: reviewed`, its hash recorded in the report. Changing it later is the explicit `--retag` path (decision 5).
2. **Development sample:** 05a live Bybit titles + the first days of 05b titles; used only to set rules (not evaluated).
3. **Evaluation sample:** real titles collected **after** the reviewed hash, from all approved sources; at least 500 titles; the window is extended until every ordinary-word coin appears in at least one title (as the coin and, where real examples exist, as the ordinary word); date range, size and hash recorded.
4. **Labels:** drafted by an agent that does not see the tagger output (which coins each title is about), stored next to the sample (Q-B8 decides committed fixtures vs cache root); the owner confirms once; confirmation recorded with the sample hash.
5. **Measurement:** `api/scripts/pair_trading_headline_accuracy.py` writes share of produced tags correct, share of labelled mentions missed, and the list of wrong tags on ordinary-word coins, with sample date, size, hash and rules hash. `$PT/test_headline_accuracy.py` asserts that list is empty. A wrong tag tightens the rule (hash changes) and repeats on a fresh sample; both runs recorded. No pass mark is invented for the two shares.

### 7. Blast radius and shared files

- **New (05b registry rows, written by PVL):** `api/data/pair_trading/headlines_xml.py`, `headlines_feeds.py`, `headlines_json.py`; `api/scripts/pair_trading_headline_accuracy.py`; `api/tests/pair_trading/test_headline_xml.py`, `test_headline_feeds.py`, `test_headline_json_sources.py`, `test_headline_accuracy.py`, `fixtures/headlines/**`; `web/lib/types/pair-trading/headlines.ts`, `web/lib/api/pair-trading/headlines.ts`, `web/components/pair-trading/headlines/**`, `web/e2e/pair-trading-headlines.spec.ts`.
- **Phase 05 own files edited:** the 05a modules in section 3, `headline_tag_rules.json`, probe and seed scripts and their tests.
- **By transfer (own lines):** `sources.json`, `budget_shares.json`, `test_sources_gate.py`, `test_budget.py`, `no_verdict.py`, `web/app/pair-trading/layout.tsx` (registry line 64: 05 mounts the lane).
- **Grants needed (owner):** G-a `web/app/pair-trading/pair-trading.css` (Phase 03 holder; append-only lane styles); G-b `sources.json` row `snapshot-governance` (`phase` "07" -> "05", approval set); G-c one line each in `api/tests/tooling_guards/test_freshness_coverage_guards.py` / `web/lib/__tests__/freshness-coverage-guard.test.ts` if the new lane container trips the chart-container guard (Phase 08 Q4 precedent).
- **Not touched:** `budget.py`, `collector.py`, `collector_jobs.py`, `dataset_registry.py`, `supervisor_adapters.py`, `deploy/**`, `.github/**`, `api/pyproject.toml`, `uv.lock`, `views.ts`, `SectionNav.tsx`, earlier E2E specs.
- **Risks:** UA leakage (tests assert absence); a feed format change disables only that source; GitHub keyless 60/hour shared per IP with any other local GitHub caller (none known [INFERENCE]); BLS/SEC blocking undeclared clients.

### 8. Budget math per host (rows `added_by` "05", ~10% share, cadence >= 60 s)

| Host | Documented limit | Share row | 05b load (calls) | Load / min | Use of share |
|---|---|---|---|---|---|
| `www.sec.gov` | 10 req/s = 600/min (pool with data.sec.gov) [131] | 40 / 60 s | press RSS 1 / 300 s + 2 Atom (8-K, S-1) / 600 s | 0.40 | 1.0% |
| `data.sec.gov` | same pool | 20 / 60 s (sum 60 = 10% of 600) | Q-B10: 0 at start (row only); max 5 CIKs / 1800 s | 0 (max 0.17) | 0-0.8% |
| `www.federalreserve.gov` | undocumented, 1 req/s assumed [23] | 6 / 60 s | 2 feeds / 300 s | 0.40 | 6.7% |
| `www.cftc.gov` | same assumption | 6 / 60 s | Q-B1: 0 while feeds are disabled (else 2 / 600 s = 0.20) | 0 | 0% |
| `www.bls.gov` | same assumption | 6 / 60 s | 1 / 300 s | 0.20 | 3.3% |
| `www.ecb.europa.eu` | same assumption | 6 / 60 s | 1 / 300 s | 0.20 | 3.3% |
| `api.gdeltproject.org` | API throttle text 1 / 5 s = 12/min [unverified: probe] | 1 / 60 s | 1 / 900 s | 0.07 | 6.7% |
| `rekt.news` | undocumented, 0.5 req/s assumed [23] | 3 / 60 s | 1 / 300 s | 0.20 | 6.7% |
| `github.com` | undocumented web feed, 1 req/s assumed [23] | 6 / 60 s | Q-B3: 10 repos / 900 s | 0.67 | 11.1% |
| `api.github.com` | 60 / 3600 s keyless [verified] | 6 / 3600 s | 1 / 1800 s = 2 / hour | 0.03 | 33% of the 10% share (3.3% of the documented limit) |
| `hub.snapshot.org` | 100 / 60 s keyless [verified] | 10 / 60 s | 1 batched query / 300 s | 0.20 | 2.0% |

05b total about 2.4 requests/min (about 3,400/day) across 11 hosts, every host far under its ~10% share; with 05a (Bybit 0.33/min of 600/min including paging worst case 0.4, 4 live status hosts 0.2/min each) the headline lane stays under 4 requests/min. Probes: 13 calls once (section 9).

### 9. Probes (one read-only call per host, run by Main on a data copy, through that copy's ledger)

`uv run --project api python -m api.scripts.pair_trading_probe_headlines --cache-root <data copy> --phase 05b` after step 17's probe extension, or the same calls by hand: `www.sec.gov/news/pressreleases.rss` (env UA), `data.sec.gov/submissions/CIK<one Q-B10 CIK>.json` (only if Q-B10 picks any), `www.federalreserve.gov/feeds/press_all.xml`, `www.cftc.gov/RSS/RSSGP/rssgp.xml` (expect disabled), `www.bls.gov/feed/bls_latest.rss` (env UA per Q-B2), `www.ecb.europa.eu/rss/press.html`, one GDELT artlist with the Q-B5 query, `rekt.news/rss/feed.xml`, one `github.com/<repo>/releases.atom`, `api.github.com/advisories?per_page=1`, one Snapshot proposals query, and `status.arbitrum.io` / `status.optimism.io` `/v3/summary.json` again to capture the full key tree (Q-B7). Output: status code, content type, root element / top-level keys, item count, the presence of DOCTYPE; no body text, no UA value. 13 calls in total. A host whose shape differs from its fixture stays off (05a rule).

### 10. Preview

On a data copy after gates: API `uvicorn` on `100.112.66.11:8150`, web on `100.112.66.11:3150`, env `SCREENER_REFRESH_WORKER=0`, `PAIR_TRADING_COLLECTOR=0`, `SCREENER_CACHE_ROOT=<copy>`; owner opens `/pair-trading` and `/pair-trading/pair`, reads each lane, sets "my two legs", changes the interval and waits one update, opens an ordinary-word coin's state, hides round-ups, opens one official link and one GDELT link, checks the status panel rows for the 05b sources.

### 11. Proposed contract changes (not written into the REF; PVL writes them after owner answers)

- **CR-P05-10 (REF 11.1):** `HeadlineItem.lane` adds `official` (SEC, Fed, CFTC, BLS, ECB) and `protocol` (GitHub releases, GitHub advisories, Snapshot); `publisher` = GDELT, rekt.news. An `official` item tagging no universe coin has `scope = market-wide`; `event_type` stays None outside `exchange-announcement`.
- **CR-P05-11 (REF 6, sources.json):** rows `sec-press`, `sec-filings`, `sec-submissions`, `fed-press`, `fed-speeches`, `cftc-press`, `bls-latest`, `ecb-press`, `gdelt-crypto`, `rekt-news`, `github-releases`, `github-advisories` approved 2026-12-09 (collect, retain, display; `retain_raw` no); `snapshot-governance` transferred 07 -> 05 and approved; `stale_after_seconds` = 3 x cadence.
- **CR-P05-12 (REF 9, budget_shares.json):** the 11 rows of section 8; `www.sec.gov` + `data.sec.gov` shares sum to 60 / 60 s; `budget.py` untouched.
- **CR-P05-13 (REF 11.1, decision 13 superseded for 05b):** metadata only for every 05b source: `summary` None, no description/body/release notes/advisory text stored; source-supplied ratings (`severity`, scores) dropped before storage.
- **CR-P05-14 (store):** runtime disabled marker carries `disabled_at` and expires after 24 h (Q-B6).
- **CR-P05-15 (decision 12):** XML rule of section 2 (stdlib ElementTree, size cap, reject-before-parse, allow-list); no new dependency.
- **CR-P05-16 (F-1):** 05b keeps the `pair_trading_collector` DatasetSpec (CR-P05-8 reuse); the lane's health comes from `HeadlinesResponse.chart_health` + `sources`; no `dataset_registry.py` edit (Q-B11).

### 12. Owner questions (05b short form, each with a recommended option)

1. **Q-B1 CFTC feeds are disabled by the CFTC since October 2026.** **Recommended:** keep the `cftc-press` row approved but build the source off (`FORMAT_DISABLED`-style, notice "feed disabled by publisher"); the daily marker retry (Q-B6) picks it up when the CFTC re-enables. Alternative: drop CFTC from 05b.
2. **Q-B2 BLS screens undeclared clients.** **Recommended:** send the same declared User-Agent read from `SEC_EDGAR_USER_AGENT` to `www.bls.gov` (no new env name, value never stored); if the probe still gets "Access Denied", BLS stays off. Alternative: drop BLS.
3. **Q-B3 GitHub releases.atom repo list.** **Recommended:** at most 10 repos, one per universe coin with a canonical node/protocol repo, e.g. `bitcoin/bitcoin`, `ethereum/go-ethereum`, `anza-xyz/agave`, `OffchainLabs/nitro`, `ethereum-optimism/optimism`, `MystenLabs/sui`, `aptos-labs/aptos-core`, `near/nearcore`; the planner derives the final list from the universe at step 7 and you confirm it.
4. **Q-B4 Snapshot spaces.** **Recommended:** only spaces of universe coins, e.g. `aave.eth`, `uniswapgovernance.eth`, `arbitrumfoundation.eth`, `opcollective.eth`, `lido-snapshot.eth`, `ens.eth`; final list from the universe at step 7, you confirm.
5. **Q-B5 GDELT query.** **Recommended:** `(bitcoin OR ethereum OR crypto OR cryptocurrency OR stablecoin OR "crypto exchange") sourcelang:english`, `timespan=15min`, `maxrecords=75`, title + link + time + domain only.
6. **Q-B6 disabled-marker expiry.** **Recommended:** 24 h expiry, one retry request a day per disabled host; a still-bad body re-latches. Alternative: keep the permanent latch (clear by deleting the file).
7. **Q-B7 Arbitrum/Optimism format.** **Recommended:** Main captures the full key tree in the 05b probe; 05b adds a third shape only if the body carries incident name, status and times; otherwise both stay off and the rows are set `pending`.
8. **Q-B8 labelled sample location.** **Recommended:** commit titles + labels + links (no body) under `api/tests/pair_trading/fixtures/headlines/accuracy/` so `test_headline_accuracy.py` runs in CI. Alternative: keep under the cache root; the test then skips off the PC.
9. **Q-B9 `headline_tag_rules.json` review.** **Recommended:** review only the one-page table of section 6.1 (ordinary-word coins, supporting phrases, uncollectable coins); answer "approve" or list corrections.
10. **Q-B10 SEC scope.** **Recommended:** `www.sec.gov` press releases RSS + current 8-K and S-1 Atom; `data.sec.gov` row added but no job until you name CIKs (for example crypto ETP trusts).
11. **Q-B11 DatasetSpec.** **Recommended:** reuse `pair_trading_collector` (CR-P05-16), no `dataset_registry.py` edit.
12. **Q-B12 grants.** **Recommended:** grant G-a (`pair-trading.css` append), G-b (`snapshot-governance` row 07 -> 05) and G-c (one guard line each if tripped).

### 13. Owner answers (09-12-26) and PVL resolutions

Owner accepted every recommended option on 2026-12-09:

- **Q-B1** CFTC: `cftc-press` approved but off; notice "feed disabled by publisher". PVL resolution: not via `FORMAT_DISABLED` (that never retries); the job writes the runtime disabled marker on a non-feed body and the Q-B6 daily retry picks the feed up when the CFTC re-enables it (1 request/day while off).
- **Q-B2** BLS: request carries the `SEC_EDGAR_USER_AGENT` value as `User-Agent`; if the probe is still blocked, `bls-latest` stays off (marker, daily retry).
- **Q-B3** GitHub releases: at most 10 repos, universe coins only; final list shown to the owner before build (step 7).
- **Q-B4** Snapshot: universe coins only; owner named aave, uniswap, arbitrum, opcollective, lido, ens; final list shown before build. PVL finding PVL-05b-4: Optimism, Lido and ENS are not in the 76-coin universe (`identity.json` 09-12-26), so "universe coins only" leaves `aave.eth`, `uniswapgovernance.eth`, `arbitrumfoundation.eth` plus any other universe coin with a verified space; the owner confirms the final list. Same rule for Q-B3 (the supplement examples Optimism and Aptos are not universe coins).
- **Q-B5** GDELT: crypto terms query, `sourcelang:english`, `timespan=15min`, `maxrecords=75`; stored fields title, url, seendate, domain only (`language`, `sourcecountry`, `socialimage` and any tone field dropped).
- **Q-B6** disabled marker: carries `disabled_at`; expires after 24 h; one retry request a day; a still-bad body re-latches.
- **Q-B7** Arbitrum/Optimism: Main captures the full key tree in the probe; a third shape is built only if incident name, status and times exist; otherwise both stay in `FORMAT_DISABLED` and their `sources.json` rows go to `pending`.
- **Q-B8** accuracy sample: committed test fixtures under `api/tests/pair_trading/fixtures/headlines/accuracy/` (titles, labels, links only).
- **Q-B9** tag rules: owner reviews the one-page table (section 6.1).
- **Q-B10** SEC: press releases RSS + current 8-K and S-1 Atom feeds; `data.sec.gov` row written, no job until the owner names CIKs.
- **Q-B11** reuse the `pair_trading_collector` DatasetSpec; no `dataset_registry.py` edit.
- **Q-B12** grants: G-a append-only lane styles in `pair-trading.css`; G-b `snapshot-governance` row `phase` 07 -> 05 (holder transfer); G-c one line each in the two freshness guards only if tripped.

The `SEC_EDGAR_USER_AGENT` value and any e-mail address are never written into the repo, a fixture, a log, a prompt or a report.

## Validate Contract (Phase 05b, 09-12-26)

Independent PVL (Opus) of the 05b supplement + section 13 against `main` `916f1a58` and the 05a code. Process files only; no source edit, no test run, no network.

### V1 Code anchors checked (all exist as the supplement says)

`HeadlineItem.lane` Literal of 3 values and `MARKET_WIDE_LANES = ("exchange-announcement", "service-status")` (models); `headlines_jobs.CADENCE_S`, `FORMAT_DISABLED`, `collector_jobs()` registered through `test_collector.PHASE05A_JOB_FACTORIES`; `headline_store.disabled()` / marker `{"at", "reason"}`, `KEEP_DAYS = 90`, `prune()` + daily `headlines-prune` job; `status_incidents.SHAPES` / `_summary_v3`; `budget.acquire/report`, `BACKOFF_S {429, 403, 418}`; pins `test_sources_gate.PHASE05A_APPROVED_IDS`, `test_budget.test_committed_share_file_holds_the_owner_approved_rows` (exact host set, `added_by` "02" except the 05a hosts); `layout.tsx` (`UniverseProvider` wraps `{children}`, one `<CoinGeckoAttribution />` outside it, pinned by `CoinGeckoAttribution.test.tsx`); `web/components/chart/ChartStatus.tsx`; `@playwright/test ^1.48.0` (has `page.clock`); `api/pyproject.toml` has no lxml/defusedxml/feedparser.

### V2 Findings and resolutions

- **PVL-05b-1 (fixed in contract, CR-P05-17):** the supplement's reasons `feed-too-large`, `feed-has-doctype`, `feed-format`, `user-agent-missing` and "feed disabled by publisher" are not in `PAIR_TRADING_CLOSED_CODES` (`supervisor_adapters.py`, not touched). Rule: the status `reason` stays a closed code (`source_unavailable`, `http_4xx`, `rate_limited`, ...); the cause is a module constant used in the marker file's `reason`, in tests and in a log line (never the UA); the UI notice "feed disabled by publisher" is fixed copy keyed by source id. No new closed code.
- **PVL-05b-2 (fixed, CR-P05-11 note):** REF 11.2 gives the Snapshot collector to Phase 07 (`governance_adapter.py`, `governance_spaces.json`). After the G-b transfer Phase 05 holds the `snapshot-governance` row and the `hub.snapshot.org` budget row; Phase 07 reuses both (no second row, no second share) and its PVL reconciles 11.2. Recorded in the REF.
- **PVL-05b-3 (fixed, ordering):** step 0 needs probe shapes before step 17 extends the probe script. Resolution: Main runs the 13 probes by hand before EXECUTE (P-steps below); step 17 extends the script for go-live only.
- **PVL-05b-4 (owner item):** Snapshot spaces / GitHub repos outside the universe (section 13 Q-B4).
- **PVL-05b-5 (fixed):** Q-B1 "FORMAT_DISABLED-style" contradicted the daily retry; section 13 Q-B1 settles it on the marker.
- **PVL-05b-6 (fixed):** `official` must join `MARKET_WIDE_LANES` (step 1 test) or market-wide official items fail validation; `protocol` does not (a protocol item always names its coin via `source-tag`).
- **PVL-05b-7 (note):** `test_budget` asserts `added_by == "02"` for every non-05a host and the exact host set; step 9 extends both with a `PHASE05B_HOSTS` tuple (own lines). `sources.json` / `budget_shares.json` rows are written at step 9 from REF CR-P05-11/12 (writing them now would break those pins before the tests move).
- **PVL-05b-8 (note):** GitHub advisories `summary` is the advisory's one-line title and becomes `title`; `description`, `severity`, `cvss`, `cwes` dropped. Snapshot keeps `id, title, space.id, created, start, end, state, link`; no `scores`, `votes`, `body`.
- Registry line 166 (`deploy/pair-trading/start-pair-headlines.ps1` launcher) is superseded by collector jobs (CR-P05-3); registry updated.

### V3 F-1..F-8

F-1 registry: 05b rows + G-a/G-b/G-c written in `phase-blast-radius-registry.md`; DatasetSpec reused (Q-B11). F-2 chart health: `HeadlinesResponse.chart_health` + `<ChartStatus />` per lane header. F-3 storage: `cache.cache_root()`, atomic writes, validators + markers under the headline store. F-4 telemetry: closed codes only (PVL-05b-1). F-5 runtime: collector jobs, `budget.acquire` before / `budget.report` in `finally`, owner restarts. F-6 data root: preview and probes on a data copy only. F-7 web: tokens only, no colour literal, one CoinGecko attribution unchanged. F-8: free and keyless; targeted tests per step, full gates once.

### V4 Budget path

Every 05b request: `sources.gated_client` (approval) -> `budget.acquire(host, 1, caller=<source id>)` -> request (SEC/BLS UA from env; missing env -> no request) -> `budget.report` in `finally` (403/429 back-off). Rows (CR-P05-12): `www.sec.gov` 40/60 s + `data.sec.gov` 20/60 s = 60 rpm (10% of 600); Fed, CFTC, BLS, ECB, github.com 6/60 s; rekt.news 3/60 s; GDELT 1/60 s; `api.github.com` 6/3600 s; `hub.snapshot.org` 10/60 s. Load about 2.4 requests/min, each host <= its share. `budget.py` untouched.

### V5 Safety and data rules

XML: stdlib `xml.etree.ElementTree` only, 2,000,000-byte cap (stream + Content-Length), DOCTYPE/ENTITY rejected before parse, RSS/Atom allow-list, malformed -> `source_unavailable`. No verdict: titles and urls are source text (CR-P05-9), checked fields, enums, copy and seeded lanes `official`/`protocol`/`publisher` through `no_verdict.py`; no score or severity field anywhere. Metadata only (CR-P05-13). 90-day prune unchanged and covers the new lanes. Missing states named: per coin `no-headlines-in-period` / `cannot-be-collected` / `source-unavailable`; per source `ok` / `stale` / `unavailable` / `not-approved` / `not-collected-yet`. AC-10: section 5 (refresh 60-900 s, default 300 s, `localStorage`, "Updated"/"Collected" times, `<ChartStatus />`, Paper/Dusk tokens, single CoinGecko attribution unaffected: the lane mounts inside `UniverseProvider`, the attribution stays outside, `CoinGeckoAttribution.test.tsx` unchanged). AC-11: section 6 procedure with Q-B8 fixtures and Q-B9 table.

### V6 Ordered gates (EVL runs each once at the end; steps run their targeted file)

- **Baseline (Phase 05a EVL):** G3 `api/tests/pair_trading` 1334 passed / 1 skipped; vitest 963 in 101 files.
- G1 steps 1-16 targeted files as listed in section 4 (red first, then green).
- G2 `uv run --project api pytest api/tests/tooling_guards api/tests/pair_trading/test_no_verdict_contract.py api/tests/pair_trading/test_sources_gate.py api/tests/pair_trading/test_budget.py api/tests/pair_trading/test_collector.py -q`: green.
- G3 `uv run --project api pytest api/tests/pair_trading -q`: >= 1334 + new 05b tests, failures 0, skipped <= 1 (the accuracy test runs in CI: committed fixtures).
- G4 `pnpm --filter web test`: >= 963 tests, 101 + new files, failures 0.
- G5 `pnpm --filter web exec tsc --noEmit --incremental false`; G6 `cd web && pnpm build:islands`; G7 `cd web && pnpm build`: rc 0.
- G8 E2E: `cd web && COMPARISON_E2E=1 SCREENER_REFRESH_WORKER=0 pnpm test:e2e -- pair-trading-headlines` plus the existing Pair Trading specs (42 at Phase 06 Stage 2b) green. Runs locally on Windows; the headline seed needs no DPAPI, so the spec carries no off-Windows skip (unlike the open backlog `supply-e2e-off-windows-skip_NOTE_08-12-26.md`, not in 05b scope). `page.clock` drives the interval; `append_new_item()` runs only with `COMPARISON_E2E=1` and the E2E cache root; no browser-side API mock.
- G9 secret scan on the 05b diff: `git diff 916f1a58 -- api web | grep -n -i -E "^\+.*(SEC_EDGAR_USER_AGENT=|[a-z0-9._-]+@[a-z0-9-]+\.[a-z]{2,})"` prints nothing (env name only, no UA value, no e-mail).
- G10 "not touched" diff empty: `budget.py`, `collector.py`, `collector_jobs.py`, `dataset_registry.py`, `supervisor_adapters.py`, `deploy/**`, `.github/**`, `api/pyproject.toml`, `uv.lock`, `views.ts`, `SectionNav.tsx`, earlier E2E specs; `pair-trading.css` append-only; guard files at most one granted line each.
- G11 independent review + mutation testing (XML rejection, size cap, allow-list, UA absence, marker expiry, lane rules, budget order).

### V7 Owner-PC steps (Main)

- **P-1 probes (before EXECUTE, 13 read-only calls, data copy ledger; SEC/BLS calls only with `SEC_EDGAR_USER_AGENT` set in Main's shell, value never echoed):** (1) `www.sec.gov` press RSS, (2) `www.sec.gov` current 8-K Atom, (3) Fed `press_all.xml`, (4) CFTC `rssgp.xml` (expect disabled), (5) BLS `bls_latest.rss`, (6) ECB `rss/press.html`, (7) one GDELT artlist (Q-B5 query), (8) `rekt.news/rss/feed.xml`, (9) one `github.com/<universe repo>/releases.atom`, (10) `api.github.com/advisories?per_page=1`, (11) one Snapshot proposals query, (12) `status.arbitrum.io` and (13) `status.optimism.io` `/v3/summary.json` (full key tree, Q-B7). Not probed: Fed `speeches.xml` and the S-1 Atom (same host and format as 3 and 2), `data.sec.gov` (no CIKs). Output kept: status, content type, size, top-level keys / element names; no UA in any output, no stored bodies.
- **P-2 preview on a data copy:** API `100.112.66.11:8150`, web `100.112.66.11:3150`, `SCREENER_REFRESH_WORKER=0`, `PAIR_TRADING_COLLECTOR=0`, `SCREENER_CACHE_ROOT=<copy>`; owner walks section 10.
- **P-3 post-merge:** `scripts/pc-sync/sync-main.ps1`; owner-approved restart of the Pair collector and of `mysite-api` (backlog `api-restart-after-merge_NOTE_09-12-26.md`); each 05b row reaches `ok` or its approved `source_unavailable` notice (CFTC, BLS if blocked, Arbitrum/Optimism per Q-B7).

### V8 Owner items before / during EXECUTE

1. Final GitHub repo list (<= 10, universe coins) and Snapshot space list (universe coins; Optimism, Lido, ENS are not in the universe) shown and confirmed at step 7.
2. Q-B9 tag-rule table review at step 16 (section 6.1).
3. `SEC_EDGAR_USER_AGENT` set as a Windows user env var before P-1.
4. Restart approvals at P-3.

Gate: PASS

### Owner decisions after P-1 probes (09-12-26; override the 05b supplement where they differ)

- **P-1 results (Main, one call each):** SEC press RSS 200 (RSS, 25 items); SEC current 8-K Atom 200 (40 entries); Fed `press_all.xml` 200 (20); CFTC `rssgp.xml` 200 (10 items, newest 2026-12-07: the "disabled since October 2026" note is wrong); BLS `bls_latest.rss` 200 with the declared UA (1 item); ECB `rss/press.html` 200 (RSS, 15); GDELT 429 on the first call; rekt.news 200 (7); `github.com/bitcoin/bitcoin/releases.atom` 200 (10); `api.github.com/advisories` 200 JSON; Snapshot 200 (3 proposals); `status.arbitrum.io/v3/summary.json` keys `page{name,url,status}`, `generalNotices[{id,name,message,url,createdAt,updatedAt}]`; `status.optimism.io` `page{name,url,status}` only.
- **Q-B1 replaced:** `cftc-press` is switched on like the other government feeds (no disabled marker, no fixed notice).
- **GDELT:** built; cadence 900 s; a 429 writes the runtime disabled marker, so the source is off for 24 h (Q-B6 expiry); Main re-probes once before merge.
- **Q-B7 resolved:** Arbitrum gets a third shape `summary-v3-notices`: each `generalNotices[]` entry -> title `name`, link `url` (else `page.url`), times `createdAt`/`updatedAt`, `source_state` = `page.status` (the `message` text is not stored); `status-arbitrum` leaves `FORMAT_DISABLED`. Optimism: `sources.json` row -> `pending`, job stays off.
- **Q-B3 final repos (10):** bitcoin/bitcoin, ethereum/go-ethereum, anza-xyz/agave, OffchainLabs/nitro, MystenLabs/sui, near/nearcore, ava-labs/avalanchego, IntersectMBO/cardano-node, paritytech/polkadot-sdk, smartcontractkit/chainlink.
- **Q-B4 final spaces (3):** aave.eth, uniswapgovernance.eth, arbitrumfoundation.eth.
- `SEC_EDGAR_USER_AGENT` is a Windows user env var; its value and any e-mail never enter the repo, logs or outputs; tests use a fake value.

## EVL + Review (Phase 05b, 09-12-26)

Independent EVL + review (Opus) of `e1c77c38..3f2c7a62` on branch `claude/pair-trading-p05b` (PR #276), plus the EVL commit below. No network from tests; worktree only; the `SEC_EDGAR_USER_AGENT` value was never read or printed.

**Deviations (Main rulings):**

- D-P05b-1: the stale "no `pt-headline*` element" assertions in `web/e2e/pair-trading-screen.spec.ts` (line 132) and `pair-trading-pair.spec.ts` (line 154) are narrowed to the still-unbuilt elements (`pt-ratio`, `pt-evidence`), and both specs now assert the headlines block exists (`pt-headlines` count 1). Same pattern as Phases 04/08.
- D-P05b-2: `web/playwright.config.ts` `testMatch` gains `pair-trading-headlines.spec.ts` (one line).
- D-P05b-3 (Main re-probe on `698d99e5`): `cftc-press` answered 403 to the default httpx User-Agent (200 earlier with a declared one), so `www.cftc.gov` joins `UA_HOSTS` (same `SEC_EDGAR_USER_AGENT` rule as BLS, Q-B2 precedent; value from env only, never stored or printed); the probe follows through `headlines_feeds.fetch`. GDELT 429 unchanged (24 h marker).
- Numeric E2E diffs from EXECUTE (spread 2.09 vs 2.10, BTC 1 h -17.26 vs -17.37): in the EVL both the head and the base `916f1a58` (temporary worktree, same command) passed `pair-trading-pair` + `pair-trading-screen`; the drift follows the seed's run time, not 05b. Not fixed here; backlog `backlog/e2e-seed-time-of-day-drift_NOTE_09-12-26.md`.

**Gates:**

- G2 (guards, no-verdict, sources gate, budget, collector) + the 05b files touched by the fixes: 416 passed.
- G3 `api/tests/tooling_guards` + `api/tests/pair_trading`: 1605 passed, 1 skipped, 9 deselected, 0 failed (run started before the two fixes; the fix files and G2 re-ran green after them).
- G4 full API: PR CI `api — pytest` on the final head, checked before merge.
- G5 vitest 976 passed / 102 files; G6 tsc rc 0; G7 islands rc 0; next build rc 0.
- G8 E2E `COMPARISON_E2E=1 SCREENER_REFRESH_WORKER=0`: the full suite ran (164); all 46 Pair Trading tests passed (headlines 4, screen 22, pair 9, supply 11) including the narrowed ones; 1 failure outside Pair Trading (`chart-comparison.spec.ts:51` /equities Paper toggle hydration timeout; not in the 05b diff).
- G9 secret scan on `git diff 916f1a58 -- api web`: nothing (env name only; tests use a fake UA). G10: `budget.py`, `collector.py`, `collector_jobs.py`, `dataset_registry.py`, `supervisor_adapters.py`, `.github`, `deploy`, `pyproject.toml`, `uv.lock`, guard files, `pairs.spec.ts` diff empty; `pair-trading.css` additions only, no colour literal; every 05b-touched file LF.

**Review:**

- XML: size cap (Content-Length + stream, 2 MB), DOCTYPE/ENTITY rejected before parse, stdlib expat, RSS/Atom allow-list: as contracted, except EVL-05b-1. Budget path every call: `ctx.permits` -> UA check -> `gated_client` -> `acquire` -> request -> `report` in `finally`. GDELT 900 s, 429 -> 24 h marker; CFTC on; Arbitrum notices shape keeps name/url/times/page status (`message` not read); Optimism `pending` + `FORMAT_DISABLED`. Status reasons are closed codes only (CR-P05-17); causes go to marker/log/tests. UI: per-lane `<ChartStatus />`, tokens only, one CoinGecko attribution (layout unchanged), guard files untouched (not tripped). AC-11 fixture is a synthetic development sample (the real 500-title evaluation sample is post-merge, section 6). The `optimism` ordinary-word change (name fires only through its supporting phrases) is correct and killed by mutation.
- EVL-05b-1 (Medium, fixed): a UTF-16/32 body spells `<!DOCTYPE` with NUL bytes, so the byte search missed it and expat expanded a declared entity (reproduced). `headlines_xml.parse` now rejects any body with a NUL byte (`feed-has-doctype`). Test: `test_wide_encoding_cannot_hide_a_doctype` (3 encodings).
- EVL-05b-2 (Low, fixed): the Arbitrum notice `url` became an outbound `href` with no http(s) check; now `http_url(notice)` or the page link. Test: `test_notice_link_must_be_http`.
- `all-data-sources.md`: the step-18 section "Pair Trading headline sources (Phase 05)" written.

**Mutation testing (31 mutants: XML guard, size cap, allow-list, UA, 304, stop reasons, budget refusal, validators, GDELT latch/cadence, UA-missing latch, marker expiry, Optimism off, market-wide rule, message/severity drop, Snapshot spaces, GDELT timespan, ordinary-word rules):** 25 killed, 6 survived: size boundary, Atom link without `rel`, Content-Length check, stream cap (the parser's own cap still rejected, so reading was unbounded in memory), UA-missing latch (JSON path), `ctx.permits` (equivalent: `sources.gated_client` repeats the check). Tests added; re-run: 5 killed, 1 equivalent.

EVL: PASS
