---
name: plan:pair-trading-phase-07-timeline
description: "Pair Trading - Phase 07: governance collector with reviewed space map, Timeline view with agenda and coverage counts, per-leg evidence panel on Pair"
date: 16-11-26
metadata:
  node_type: memory
  type: plan
  feature: pair-trading
  phase: phase-07
---

# Phase 07 - Timeline and Leg Evidence

**Program:** pair-trading
**Umbrella plan:** process/features/pair-trading/active/pair-trading_16-11-26/pair-trading-umbrella_PLAN_16-11-26.md
**Date**: 16-11-26
**Complexity**: COMPLEX (one phase of a 9-phase program)
**Status**: ⏳ PLANNED
**Phase status:** ⏳ PLANNED
**Report destination:** process/features/pair-trading/active/pair-trading_16-11-26/phase-07-timeline_REPORT_16-11-26.md (flat in the program task folder)
**SPEC (frozen):** process/general-plans/active/pair-trading_16-11-26/pair-trading_SPEC_16-11-26.md
**Contracts:** pair-trading-contracts_REF_16-11-26.md. **Ownership:** phase-blast-radius-registry.md (Phase 07 rows)

**TL;DR:** After this phase the section has its third and last view, Timeline: one row per coin with a dated event in view, your two legs always pinned with a stated reason when empty, event kinds told apart by shape, month-only dates drawn as spans, the same events as a date-ordered list, and three coverage counts. The Pair view gains the per-leg evidence panel (next unlocks, tagged headlines, other supply evidence, narrative), with a stated reason for every empty category. Governance votes are collected from Snapshot through an owner-reviewed coin-to-space map. Nothing is built until this plan passes validation and you say "ENTER EXECUTE MODE" for Phase 07.

Quick links: [Purpose](#purpose) / [Entry Gate](#entry-gate) / [Checklist](#implementation-checklist) / [Acceptance Criteria](#acceptance-criteria) / [Exit Gate](#exit-gate) / [Verification Evidence](#verification-evidence) / [Handoff](#resume-and-execution-handoff)

---

## Purpose

Phases 05 and 06 each produce dated events (exchange announcements incl. market-wide rows; unlocks with revisions) but show them only in their own surfaces (side lane, coin drawer). This phase adds the one missing producer (governance votes), composes all three into the Timeline view (AC-17, SPEC outcomes 30-34), and places the Phase 05 and 06 evidence next to the chosen legs on the Pair view (AC-9, SPEC outcome 15). It finishes the workspace: after it there are exactly three views (Screen, Pair, Timeline) plus the headline side lane, and no further view is ever added by this program.

What this phase is not: it does not recompute any unlock measure, headline tag or supply figure (those stay in Phase 05 and 06 analytics and are read through their functions); it adds no macro, options-expiry, upgrade or airdrop calendar (SPEC research candidates); it shows no size threshold, countdown, colour for direction, or any wording about what an event means for price.

## Overview

Context to load at RESEARCH: `process/context/all-context.md` (router), `architecture.md`, `operating-instructions.md`, `north-star.md`, `decisions.md` (D-2, D-16, D-26, D-32), `data-sources/all-data-sources.md` ("New dataset workflow"), `tests/all-tests.md`; the frozen SPEC (section 6 outcomes 30-34, outcome 15, AC-9, AC-17, B2, B7); the contracts REF (sections 2, 3, 4, 6, 10, 11.2, 11.3, 11.4, 13, 14); the VERIFIED reports of phases 04, 05, 06 and 08.

Inputs this phase builds on (all PROPOSED in the REF; none exists on 16-11-26; every one is re-checked at Step 0):

| Need | Contract | Owner |
|---|---|---|
| Event model | `api/models/pair_trading/events.py :: EventRecord` (REF 11.4), frozen | 01 |
| Announcement and market-wide events | `api/analytics/pair_trading/headlines.py :: announcement_events(coin_ids, start, end)`; items with `scope == "market-wide"` (REF 11.3) | 05 |
| Unlock events and schedule coverage | `api/analytics/pair_trading/supply.py :: unlock_events(coin_ids, start, end)`, `schedule_coverage()` (REF 11.4) | 06 |
| Headline, unlock, supply payloads and their web components | `/headlines`, `/supply/*`; `web/components/pair-trading/headlines/**`, `supply/**` | 05, 06 |
| Universe, narratives, selection | `api/data/pair_trading/universe.py :: load()`; `web/lib/pair-trading/selection.ts` (`long`, `short`, `narr`) | 01 |
| Pair page | `web/app/pair-trading/pair/page.tsx` (04, then 08, then this phase) | 04 |
| Source gate and status | `sources.permits`, `sources.record_status` | 01 |

Facts from research that shape the design (SPEC B2, 15-11-26, to be re-read): about 15 universe coins had a dated unlock in the following 120 days (47 events on 38 days), so a row per coin is readable; unlock size ranged from 0.05% to about 35% of circulating supply, so size cannot be drawn on a linear scale; 30 of 74 coins have no schedule in the unlock source.

Contract points this plan relies on (requested by this plan on 16-11-26, accepted by the contract owner and now in the REF and registry; re-read at Step 0.2):

| Where | Contract | Used in |
|---|---|---|
| REF 11.4 | `EventRecord.id` from `announcement_events` equals the `HeadlineItem.id`; from `unlock_events` it equals the unlock event `id` in `/supply/unlocks`. Title, link and recipient label are looked up by that id | D2, F4 |
| REF 11.4 | `supply.schedule_coverage() -> dict[coin_id, ScheduleCoverage]` (`state`: `has-schedule` \| `zero-events` \| `no-schedule-in-source`, `covered_from`, `covered_to`, `prov`); `headlines.announcement_coverage() -> dict[source_id, LaneCoverage]` (`first_collected_at`, `last_collected_at`, `state`, gaps); this phase's `governance.vote_coverage()` in the same shape per coin. "No event in range" only inside the covered span; outside it the row reads not covered, with the span shown | C2, D3 |
| REF 13 | "proposal choice label" is in the closed `source_text` list | B2, E1 |
| REF 10 | `/evidence` returns five per-leg blocks; the fifth, `dated_events`, is the SPEC's "catalyst strip for the two legs": the `/timeline` composition limited to the two legs, shown inside the evidence panel, no new view | D6, F5 |
| registry, Phase 07 by transfer | `web/playwright.config.ts` for one env name, `PAIR_TRADING_GOVERNANCE_SPACES_PATH` | G2 |

### Execution strategy (vc-agent-strategy-compare, Simple Mode, recorded 16-11-26)

| Signal | Present | Evidence |
|---|---|---|
| S1 multi-package (3+) | No | `api/` and `web/`; `deploy/pair-trading/` is three launcher files, not a package |
| S2 schema/API surface | Yes | two new public paths, a new store, a reviewed map schema |
| S3 3+ viable directions | No | producers, event model and surfaces are fixed in the REF |
| S4 phase program | Yes | 9 phases |
| S5 depth requested | No | |
| S6 high-risk class | Yes | public API, external-source trust boundary (Snapshot), a new scheduled task |
| S7 5+ files | Yes | about 45 new files, 8 shared files edited by transfer |

Score 4/7 (HIGH).

| Strategy | Agent count | Verdict |
|---|---|---|
| Sequential | 7 (one per loop step) | **Chosen.** Governance -> composition -> API -> web is a chain, and eight shared entry files are held by this phase alone; a second writer would break the one-holder rule. |
| Parallel subagents | 1 + 2 (api, web) + 1 merge = 4 for EXECUTE | Rejected: the web half needs the final response models, and both halves edit the gate lists and the seeder runner. |
| Workflow | P7 x A1 x I1 = 7 | Rejected: no workflow runner in this harness; item count is known. |
| Agent team | M3 x R1 = 3 | Fits the score, but team tooling is unavailable here and the supervised gates remove the need for live cross-talk. |

Recommended: sequential, one agent per loop step, opus only for EXECUTE, sonnet elsewhere; EVL by an independent tester. Cost guard not triggered. No subagents are spawned by the execute worker. The owner confirms this before EXECUTE.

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

---

## Entry Gate

- Freshness rules (added 07-12-26): the plan supplement maps every step to umbrella rules F-1..F-8 (`## Global Constraints` > "Freshness and platform rules for Phases 05-09", RFC-004/005; base `main`). The timeline composes existing datasets: its endpoint lists them in `serves_sections` of the specs it reads and carries `chart_health`; its container mounts `<ChartStatus />`. PVL checks this.
- Phases 04, 05, 06 (both stages) and 08 are ✅ VERIFIED, with their reports in the program folder. Phase 08 has released `web/app/pair-trading/pair/page.tsx` and `web/e2e/pair-trading-pair.spec.ts`; Phase 04 has released `views.ts`, `SectionNav.tsx` and `web/islands/entry.js`.
- This plan's `## Validate Contract` is written by vc-validate-agent (PVL). Today it is a placeholder, so EXECUTE is blocked.
- The owner said "ENTER EXECUTE MODE" for Phase 07.
- For Steps A7, B5 (integration pin) and H only (live Snapshot calls): the Snapshot governance row in `sources.json` (the id Phase 01 gave it; read at Step 0.1, not renamed) is validated (documentation and terms read at RESEARCH, real shape pinned) and approved by the owner with scope `collect`, `retain`, `display`. Steps A-G on fixtures need no provider call and do not wait for this.
- At least one exchange-announcement source approved and collecting under Phase 05 (needed for the real market-wide rows, REF 11.3).
- A work branch from the agreed base, containing the VERIFIED commits of phases 01-06 and 08, with none of the unrelated modified files of the 16-11-26 checkout.
- A saved test baseline for the base commit (pytest, vitest, tsc, island build, the section's E2E specs, `pairs.spec.ts`), so gates read "no failure beyond the baseline" (D-32).
- Owner decision needed inside the phase, not before it: the one-time review of `governance_spaces.json` content (Step A7) and the registration of the governance scheduled task (Step H3, an outward-facing action and a hard stop).

---

## Blast Radius

Exact list: `phase-blast-radius-registry.md`, section "Phase 07". Summary:

- New, API: `api/data/pair_trading/governance_adapter.py`, `governance_store.py`, `governance_spaces.json`; `api/analytics/pair_trading/governance.py`, `timeline.py`, `evidence.py`; `api/models/pair_trading/timeline.py`; `api/routers/pair_trading/timeline.py`; `api/scripts/pair_trading_collect_governance.py`, `api/scripts/pair_trading_seed/timeline.py`; `api/tests/pair_trading/test_governance*.py`, `test_timeline*.py`, `test_evidence*.py`, `fixtures/governance/**`.
- New, deploy: `deploy/pair-trading/start-pair-governance.ps1`, `register-governance-task.ps1`, `README-governance.md`.
- New, web: `web/app/pair-trading/timeline/page.tsx`, `web/components/pair-trading/timeline/**`, `web/components/pair-trading/evidence/**`, `web/islands/pair-trading-timeline.svelte`, `web/lib/api/pair-trading/timeline.ts`, `web/lib/types/pair-trading/timeline.ts`, `web/e2e/pair-trading-timeline.spec.ts`, vitest for these.
- Edited by transfer, own lines only: `api/routers/pair_trading/__init__.py` (one import, one include), `api/scripts/seed_e2e_pair_trading.py` (one call), `api/data/pair_trading/sources.json` (the governance row only), `api/tests/pair_trading/no_verdict.py` and `test_no_verdict_contract.py` (this phase's models, seeded requests, source-text fields), `web/lib/pair-trading/views.ts` + `web/components/pair-trading/SectionNav.tsx` (adds Timeline), `web/app/pair-trading/pair/page.tsx` (mounts the evidence panel), `web/islands/entry.js` (one mount export), `web/e2e/pair-trading-pair.spec.ts` (evidence scenarios), `web/playwright.config.ts` (one env name).
- Risk tier: RT4 (a new runtime one-shot with a scheduler launcher), plus Playwright. New external host `hub.snapshot.org`. No new dependency: the adapter uses the HTTP client already in `api/pyproject.toml` (confirmed at Step 0.5; otherwise stop and ask).
- Not touched: everything in the registry's forbidden list; the Phase 05 and 06 analytics, stores, adapters and components (read and imported, never edited); `common.py`, `events.py`, `selection.ts`; `api/main.py`; `web/app/pair-trading/layout.tsx`; `.github/**`; the perp lane.

---

## Implementation Checklist

Each step ends with its own test gate; fix inside the step before moving on. Names are from the contracts REF; do not rename.

### Step 0 - Pre-phase research (RESEARCH loop step; present findings and STOP)

- [ ] 0.1 Read the VERIFIED reports of phases 04, 05, 06, 08 and re-read in source: `EventRecord`, `announcement_events`, `unlock_events`, `schedule_coverage`, the functions behind `/headlines` and `/supply/*`, the per-coin headline states, the Phase 06 revision records, the Pair page's current structure, `views.ts`, `entry.js`. Record any drift from the REF.
- [ ] 0.2 Re-read REF 10, 11.4 and 13 and confirm that Phase 05 and 06 built the pinned ids and coverage readers as written. If a producer differs, stop and report to the contract owner; do not add an adapter layer that guesses.
- [ ] 0.3 Snapshot, read-only (documentation and terms pages only, no data call): the documented GraphQL endpoint and `proposals` and `spaces` fields, the keyless request limit and any key requirement, terms for storing and showing proposal titles and results, which fields are the hub's own judgments (for example a flagged or spam mark) and must be dropped. Write the findings into the report and propose the Snapshot governance row's `docs_url`, `hosts`, `key_required` and `stale_after_seconds`.
- [ ] 0.4 Draft the space map candidates for the universe (read-only: each project's own documentation or governance page naming its space id). List for each coin: space id, evidence reference, or "no governance source found". No Snapshot data call.
- [ ] 0.5 Confirm the HTTP client, the one-shot exit-code precedent (`api/scripts/snapshot_liqtide.py`), the launcher precedent used by phases 05 and 06 under `deploy/pair-trading/`, and how the Pair page and the islands are mounted today.
- [ ] 0.6 Check the three existing guard tests and the section gate against the planned names, enum values and copy in this plan (no token from `TOKENS`, none from REF 13).
- [ ] 0.7 Record the test baseline. Present findings and the source-approval request to the owner. PAUSE.

### Step A - Reviewed coin-to-space map

- [ ] A1. `api/data/pair_trading/governance_spaces.json`: `{"as_of", "status": "proposed | reviewed", "spaces": {"<coingecko-id>": [{"space_id", "status": "verified | unverified | none", "evidence": {"method": "project-docs | project-site | governance-forum | owner-check", "ref", "checked_at"}, "valid_from", "valid_to", "note"}]}}`. Key is the CoinGecko id, as in `identity.json`.
- [ ] A2. Rule for `verified` (technical default, same discipline as REF 5): a primary reference controlled by the project names that exact space id. A name or ticker match alone is `unverified`. A coin with no row, or only `unverified` or `none` rows, reads "no governance source for this coin", a stated condition; its space is never queried.
- [ ] A3. Reader in `governance_store.py`: `load_spaces() -> SpaceMap`, `space_for(coin_id) -> list[Space]` (verified only), `governance_state(coin_id) -> ValueState` (`ok` path, `not-covered` for no row, `identity-unverified` for unverified rows). Path override `PAIR_TRADING_GOVERNANCE_SPACES_PATH`, resolved at call time, refused by the seeder when it points at the real file.
- [ ] A4. Fixture `api/tests/pair_trading/fixtures/governance/spaces.json`: one verified coin, one unverified (name match only), one coin with two spaces, one coin with no row.
- [ ] A5. `test_governance_spaces.py`: unverified and missing rows yield no space and the stated condition; a malformed row fails loudly with the coin named; a duplicate space id under two coins fails; the override is honoured when set after import.
- [ ] A6. Run the touched test file - green.
- [ ] A7. Owner review (after Step 0.4 evidence, before Step H): the owner reads the proposed rows and approves the content; `status` becomes `reviewed` in a commit citing the review. Rows the owner does not accept stay `unverified`.

### Step B - Governance adapter, store and one-shot collector

- [ ] B1. `governance_adapter.py`: `fetch_proposals(space_ids, since) -> list[ProposalRow]`. Calls `sources.permits(<Snapshot governance source id>, "collect")` before any client is built; anything but approved returns `source-not-approved` and makes no request. One documented GraphQL query, paged, with the pacing found at Step 0.3; stops at the first rate-limit response and records it.
- [ ] B2. Allow-list projection at the adapter boundary (field names listed in the module): proposal id, space id, title, link, created, start, end, state as published, choice labels, vote totals per choice, total. Everything else is dropped before any write, including any hub-side flag or quality mark. Title and choice labels are verbatim third-party text (`source_text`).
- [ ] B3. `governance_store.py`: `cache/pair_trading/governance/<space_id>.parquet` written atomically (the `cache._atomic_to_parquet` pattern, called, not copied into a changed `cache.py`), read through the UTC-pinned connection pattern. Rows keep `first_seen_at` and `fetched_at`; a proposal whose `start`, `end` or totals change keeps the new values with the fetch time, and the earlier `start`/`end` in a `prior` column so a moved vote period stays visible. Closed proposals are retained. Staleness threshold declared next to the adapter.
- [ ] B4. `api/scripts/pair_trading_collect_governance.py`: one-shot; loads the reviewed map, refuses to run when the map `status` is not `reviewed` unless `--fixture` is given, fetches verified spaces only, writes the store, calls `sources.record_status`, exits with the `snapshot_liqtide.py` exit-code contract (0 ok, non-zero partial or failed, with the reason on stderr).
- [ ] B5. Tests: `test_governance_adapter.py` (recorded-shape fixture; a fixture row carrying a hub flag proves the field is absent after projection and on disk; unapproved source builds no client, with the injected client factory asserted not called; rate-limit response stops the run; opt-in `-m integration` real-shape pin, not run in CI), `test_governance_store.py` (write then read across the Parquet/DuckDB boundary; UTC round trip; a changed period keeps `prior`; first write of `first_seen_at` wins), `test_governance_collect.py` (map not reviewed -> refuses; partial failure -> non-zero exit and `unavailable since` recorded with the last success kept). Module-level autouse fixture depending on `isolated_cache`; no test reaches the network.
- [ ] B6. Run the touched test files - green.

### Step C - `vote_events`

- [ ] C1. `api/analytics/pair_trading/governance.py :: vote_events(coin_ids, start, end) -> list[EventRecord]`: `kind="governance-vote"`, `date_precision="instant"`, `start` and `end` = the vote's open period (always both, as the `EventRecord` validator requires), `announced_at` = creation time, `scheduled_for` = period start, `observed_at` = period end once the source reports the vote closed, `size` and `size_measure` null, `prov` with `source_id`, `observed_at`, `fetched_at`. A vote overlapping the range by any part of its period is in range.
- [ ] C2. `vote_coverage() -> dict[coin_id, LaneCoverage]` (REF 11.4 shape: `first_collected_at`, `last_collected_at`, `state`, gaps) for each coin with a reviewed space; a coin with no space row is "no governance source for this coin". Absence of a vote is claimed only inside the covered span.
- [ ] C3. `vote_detail(event_ids)`: title, link, state as published, choice labels and totals, for display next to the event; source fields shown as data, with no computed outcome wording.
- [ ] C4. `test_governance_events.py`: hand-built proposals give the exact expected records (period edges, a vote straddling the range start, a vote still open with `observed_at` null, a moved period); an unmapped coin yields no event and the stated coverage condition; a failed source yields the last good events with `source-unavailable` and its date.
- [ ] C5. Run the touched test file - green.

### Step D - Timeline composition and per-leg evidence (analytics)

- [ ] D1. `api/analytics/pair_trading/timeline.py :: compose(start, end, long, short, narr) -> Timeline`. Reads only `announcement_events`, `unlock_events`, `vote_events` and the three coverage readers. No fetch, no recomputation of any measure, no merging of two events into one.
- [ ] D2. Rows: one row per coin with at least one event overlapping the range; market-wide rows (`coin_id is None`), one per announcement source; the `long` and `short` coins always present and pinned first, in that order, even with no event. Row order after the pins is the universe order (no computed position field). The narrative filter removes non-leg rows only; the legs are never filtered out.
- [ ] D3. Per-row, per-kind coverage (`KindCoverage {kind, state: ValueState, reason, covered_from, covered_to}`): `unlock` from `schedule_coverage()` (`no-schedule-in-source` reads "no unlock schedule in the source" and is `not-covered`; `zero-events` is its own stated condition), `listing`, `delisting` and `market-wide` from `announcement_coverage()` per source, `governance-vote` from `vote_coverage()`. An empty pinned leg shows its reason per kind. The phrase "no event in range" is produced only for a kind whose covered span contains the whole requested range; for any part outside it the row reads "not covered" with the span shown, and a collection gap inside the range is named with its dates.
- [ ] D4. Three counts (SPEC outcome 34), a partition of the universe after the narrative filter: `coins_shown` (rows drawn, legs included), `coins_with_schedule_nothing_in_range` (unlock schedule present, no row), `coins_without_schedule_source` (no schedule in the unlock source, no row); plus `hidden_by_filter` and `total`. A test asserts the first three sum to `total - hidden_by_filter`.
- [ ] D5. Display facts computed once on the server (C-10): month and quarter events keep `date_precision` and their `start`/`end` span and are never given a day; `date_basis` per event is which of `announced_at`, `scheduled_for`, `observed_at` are present; unlock `draw_scale` in [0, 1] from the event's named `size` measure on a fixed logarithmic scale with stated lower and upper limits (proposal: 0.05% and 50% of circulating supply, clamped; limits confirmed at INNOVATE), null when the size is not `ok`, in which case the marker has the fixed minimum size and the text "size unavailable". The printed number is always the `Sourced` size with its measure name, never the scale.
- [ ] D6. `api/analytics/pair_trading/evidence.py :: leg_evidence(long, short) -> PairEvidence`: per leg five blocks (REF 10, AC-9). Four are read from the Phase 05 and 06 functions that back `/headlines` and `/supply/*` and from the universe: `unlocks` (next unlocks with the four named measures as produced by Phase 06), `headlines` (items tagged to the leg), `supply` (one entry per supply family), `narrative` (memberships and primary). The fifth, `dated_events`, is the leg's row from `compose` for a stated forward window with the same per-kind coverage. Each block is `{items, state, reason, sources}`; when `items` is empty, `reason` is required and comes from a closed list: unlocks `no-unlock-schedule-in-source` | `schedule-has-no-upcoming-unlock` | `source-unavailable` | `source-not-approved`; headlines the three Phase 05 states `no-headlines-in-period` | `cannot-be-collected` | `source-unavailable`; supply per family `not-covered` | `source-unavailable` | `not-collected-yet`; narrative `unassigned` | `narrative-list-unavailable`; dated events the per-kind coverage reasons of D3. A model validator rejects an empty block without a reason.
- [ ] D7. Tests `test_timeline_compose.py` (hand-built producers: each kind, a month-precision and a quarter-precision event, a vote period, a market-wide row, an empty leg, a coin with no schedule source, a coin with a schedule and nothing in range, a revised unlock; exact expected rows, counts, coverage reasons and `draw_scale` golden values at the lower limit, the upper limit, beyond both, and missing size; the same event id never appears twice; one producer failing leaves the other kinds intact and marks that kind `source-unavailable`), `test_evidence.py` (one leg fully covered, one leg with no schedule and no headlines: every category of the second leg has its exact reason; a supply family outside coverage reads `not-covered`, never zero; values equal those of the Phase 05 and 06 functions called directly).
- [ ] D8. Run the touched test files - green.

### Step E - Models, router, gate lists

- [ ] E1. `api/models/pair_trading/timeline.py`: `TimelineResponse {range, rows[], market_wide_rows[], agenda[], counts, kinds_coverage, sources, generated_at}`, `TimelineRow {coin_id, symbol, pinned: "long" | "short" | None, events[], coverage[]}`, `TimelineEvent {record: EventRecord, date_basis, draw_scale, title, url, detail}` with `title` and choice labels marked `json_schema_extra={"source_text": True}`, `EvidenceResponse`. `agenda[]` is the same event ids in date order (start, then coin order), built by the same function as the rows. `EventRecord` is embedded unchanged.
- [ ] E2. `api/routers/pair_trading/timeline.py`: `GET /timeline?start=&end=&long=&short=&narr=` and `GET /evidence?long=&short=`. Store reads only. Symbols validated against the universe (404 unknown, 422 malformed); `long == short` is 422; `end <= start` or a range longer than the stated maximum is 422; default range stated in the response. Missing legs are allowed on `/timeline` (no pinned rows) and required on `/evidence`.
- [ ] E3. `api/routers/pair_trading/__init__.py`: one import and one `router.include_router(timeline.router)`.
- [ ] E4. `no_verdict.py` and `test_no_verdict_contract.py`: add the two response models, seeded requests for both paths, and the source-text fields of this phase. No other phase's lines are changed.
- [ ] E5. `test_timeline_router.py`, `test_evidence_router.py`: shapes; 404 and 422 cases; every response carries `sources` and `generated_at`; the agenda id set equals the row event id set; no `0`, empty string or blank stands for a missing value; only the paths of phases 01-08 exist under `/api/pair-trading/`. The planted-label check goes red for a planted field name, enum value and payload word in this phase's models and stays green for the same word in a proposal title.
- [ ] E6. Run the touched test files with the three existing guard tests - green, existing guard files unmodified.

### Step F - Web: Timeline view, agenda twin, evidence panel

- [ ] F1. `web/lib/types/pair-trading/timeline.ts` mirroring the models; `web/lib/api/pair-trading/timeline.ts` (`getTimeline`, `getEvidence`, through the Phase 01 client). The web app computes nothing: positions come from `start`, `end` and `draw_scale`.
- [ ] F2. `web/islands/pair-trading-timeline.svelte` + one mount export in `web/islands/entry.js`: time across, one row per coin, pinned leg rows first, market-wide rows in their own band. Kinds told apart by shape in one neutral colour, never red or green: unlock = diamond sized by `draw_scale` with the size number and measure name printed beside it; listing = circle; delisting = square; governance vote = a bar across its open period; market-wide = a full-height tick in the market-wide band. A month or quarter event is a bracketed span with the text "date: month" or "date: quarter", never a point. Date basis is told apart by outline: announced = dashed outline, scheduled = solid outline, observed = filled. A revised unlock shows the revision mark and its earlier value through the Phase 06 revision component. A legend states the shapes, the outline meanings and the fixed size limits.
- [ ] F3. `web/app/pair-trading/timeline/page.tsx` + `web/components/pair-trading/timeline/**`: range controls, the island, the counts line ("N coins shown, N with a schedule but nothing in range, N with no schedule source", plus hidden by filter), per-kind coverage notes, and the reason text on an empty pinned leg. Uses `usePairSelection()`; legs and narrative filter come from the URL and survive reload. `views.ts` gains the Timeline entry and `SectionNav.tsx` shows the third link.
- [ ] F4. Agenda twin `web/components/pair-trading/timeline/Agenda.tsx`: a plain date-ordered list of the same events (date or span text, coin, kind in words, size number with measure, source and date, title and link where the producer gives them, rendered with `data-source-text`). It is the accessible equivalent of the chart and is always rendered.
- [ ] F5. `web/components/pair-trading/evidence/**` and one mount in `web/app/pair-trading/pair/page.tsx`: two columns, long and short, each with the five blocks; the first four are built from the Phase 05 and 06 components, `dated_events` from the Agenda component of F4 limited to that leg. An empty block renders its reason phrase from `format-value-state.ts` wording or the block's own closed list, never an empty box. Every item shows source and date. A link opens the Timeline with the same selection.
- [ ] F6. Vitest: every shape and outline branch; month and quarter span rendering; empty pinned leg with each reason; counts line; agenda order and id parity with the rows; each evidence empty reason; API error keeps the last data with a dated note; rendered-copy check against the forbidden word list with source-text elements excluded. Mutation-check each distinct render branch once.
- [ ] F7. Run `pnpm --filter web test` for the touched files, `pnpm --filter web exec tsc --noEmit --incremental false`, `cd web && pnpm build:islands` - green.

### Step G - Seeder and E2E

- [ ] G1. `api/scripts/pair_trading_seed/timeline.py` (`seed(today) -> dict`, `check(facts) -> list[str]`): writes governance rows and a fixture space map through the real writers, relies on the Phase 05 and 06 seeds for announcements and unlocks, runs the real `compose` and `leg_evidence`, and `check()` fails with the missing states unless all are present: one event of each kind; a month-precision event; a vote period; a market-wide row; a revised unlock; an announced-only, a scheduled and an observed event; an empty leg with a reason; a coin with a schedule and nothing in range; a coin with no schedule source; a coin with no governance source; a requested range reaching outside a kind's covered span; a leg fully covered in all five evidence blocks; a leg with no schedule and no headlines. One explicit call added to `seed_e2e_pair_trading.py`.
- [ ] G2. `PAIR_TRADING_GOVERNANCE_SPACES_PATH` added to `apiEnv` in `web/playwright.config.ts` (one line, while this phase holds the file), pointing at the fixture map the seed writes.
- [ ] G3. `web/e2e/pair-trading-timeline.spec.ts`: the third nav link opens the view; a row per coin with an event; both legs pinned, the empty one showing its reason; each kind's shape present (asserted by a stable `data-kind` attribute and shape element, not by colour); the month event is a span with "date: month"; the unlock size number is printed; the agenda lists exactly the manifest's event ids in date order; the three counts equal the manifest; the narrative filter changes rows and counts but not the legs; reload keeps the selection; exactly three section nav links exist; visible text contains no forbidden word.
- [ ] G4. `web/e2e/pair-trading-pair.spec.ts` (own scenarios only): the covered leg shows items with source and date in all five blocks; the uncovered leg shows "no unlock schedule in the source", "no headlines in this period" (or the seeded state's phrase) and its dated-events reason per kind; no block is an empty box.
- [ ] G5. `test_timeline_seed.py`: the seed's `check()` is proven to fail when a designed state is removed.
- [ ] G6. Run `cd web && SCREENER_REFRESH_WORKER=0 pnpm test:e2e -- pair-trading-timeline pair-trading-pair` - green.

### Step H - Owner-PC real data and scheduler (needs the Snapshot approval and the reviewed map)

- [ ] H1. `deploy/pair-trading/start-pair-governance.ps1`, `register-governance-task.ps1`, `README-governance.md`, following the Phase 05 and 06 launcher pattern. The cadence proposal and the request count per run are stated in the README from Step 0.3.
- [ ] H2. Owner runs the one-shot once by hand on the PC. Recorded in the report: spaces queried, proposals stored per coin, the `-m integration` shape pin result.
- [ ] H3. HARD STOP: the owner registers the scheduled task (or declines). The worker does not register it.
- [ ] H4. Real minimums, REF 11.2 and 11.3, read on the owner's PC against the real store and recorded with coin names: real proposals for at least 3 universe coins with reviewed spaces, visible as vote periods on the Timeline; real market-wide rows from at least one approved announcement source, visible in the market-wide band. Below either minimum the phase is 🚧 BLOCKED and goes to the owner; a "source unavailable" band does not count.
- [ ] H5. Full gates once (Exit Gate).

---

## Acceptance Criteria

| ID | Criterion | Proven by |
|---|---|---|
| P07-1 (AC-17) | One row per coin with an event in view; the two chosen legs always have a row, with a stated reason when empty | `test_timeline_compose.py`; `pair-trading-timeline.spec.ts` |
| P07-2 (AC-17) | Kinds are told apart by shape, never by red or green; a vote is drawn as its open period; unlock size is drawn within fixed limits and its number is printed | `test_timeline_compose.py` (`draw_scale` golden values); vitest shape branches; E2E |
| P07-3 (AC-17) | A month- or quarter-only date is a span marked as such; announced, scheduled and observed are distinguishable | compose test; vitest; E2E |
| P07-4 (AC-17) | The date-ordered list shows the same events as the chart | router test (id set equality); E2E against the manifest |
| P07-5 (AC-17) | Three counts are stated and sum correctly; "no event in range" appears only for covered coins and dates | compose test (partition and coverage cases); E2E |
| P07-6 (AC-9) | Per leg: next unlocks, tagged headlines, other supply evidence and narrative, each with source and date; an empty category shows its stated reason | `test_evidence.py`; `pair-trading-pair.spec.ts` |
| P07-7 (REF 11.2) | Governance votes come only from spaces with reviewed evidence; an unmapped coin reads "no governance source for this coin"; real proposals for at least 3 universe coins | `test_governance_spaces.py`, `test_governance_events.py`; owner-PC record (H4) |
| P07-8 (REF 11.3) | Real market-wide rows from an approved announcement source are shown | seeded scenario; owner-PC record (H4) |
| P07-9 (C-12, AC-20 part) | No Snapshot request without approval; a failed or stale governance source marks only its kind and keeps the last good data dated | `test_governance_adapter.py`; compose failure case |
| P07-10 (AC-19 part) | No verdict field, value or wording in this phase's schemas, payloads or rendered copy; hub-side flags never reach disk | `test_no_verdict_contract.py` additions; adapter projection test; vitest and E2E copy checks |
| P07-11 | The workspace has exactly three views and the headline side lane; no fourth link or page | E2E nav assertion; path assertion in the router test |
| P07-12 | Phase 05 and 06 figures are shown, not recomputed | `test_evidence.py` equality with the producers' functions; no edit under their files (`git diff --stat`) |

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
# Expected: exit 0 (pair-trading-timeline island built)

cd web && SCREENER_REFRESH_WORKER=0 pnpm test:e2e -- pair-trading-timeline pair-trading-pair pair-trading-screen pair-trading-headlines pair-trading-supply pairs
# Expected: all pass; pairs.spec.ts unmodified

git diff --stat <base>..HEAD -- api/routers/pairs.py web/app/pairs web/components/pairs api/analytics/attention api/data/attention api/models/pair_trading/common.py api/models/pair_trading/events.py web/lib/pair-trading/selection.ts api/data/cache/perp .github
# Expected: empty
```

- All checklist items checked, including A7 (map reviewed) and H2-H4 with the report naming the coins and sources that met the real minimums.
- Regression: the Screen, Pair, headline and supply E2E specs of earlier phases and `/pairs` pass.
- Independent tester re-ran the gates; the owner opened the Timeline and the Pair evidence panel on the PC and confirmed (User Confirmation).
- Phase report written to the report destination above.

What green proves: the Timeline and its list show the same composed events with honest coverage, governance and market-wide rows carry real approved-source data, and each leg's evidence is shown with a reason wherever it is empty. What it does not prove: that a Snapshot space's votes are binding for the project, that any schedule is correct, or anything about price behaviour around an event.

---

## Blockers That Would Justify BLOCKED Status

- Any of phases 04, 05, 06, 08 not VERIFIED; the validate-contract still a placeholder; no "ENTER EXECUTE MODE" from the owner.
- The Snapshot source not approved, or its terms forbid storing or showing proposal text: Steps A-G can finish on fixtures, the phase stays at 🧪 TESTING and is not VERIFIED on fixtures alone.
- Fewer than 3 universe coins with a reviewed space returning real proposals, or no real market-wide row from an approved announcement source (REF 11.2, 11.3).
- The owner has not reviewed `governance_spaces.json` (A7).
- A producer of Phase 05 or 06 does not supply event ids or coverage in the shape pinned in REF 11.4, and the contract owner has not decided.
- A needed edit falls outside the Phase 07 registry rows, or a shared file is still held by another phase.
- An existing guard test, an earlier phase's E2E spec or `pairs.spec.ts` fails because of this phase's change.

---

## Phase Loop Progress

Orchestrator reads this before deciding which subagent to spawn next. The canonical 7-step inner loop
`R → I → P → PVL → E → EVL → UP` SKIPS SPEC (SPEC ran once in the outer program loop).

- [ ] 1. RESEARCH — research-agent: Step 0 done; upstream reports read; test context loaded; plan drift checked; findings shown to the owner
- [ ] 2. INNOVATE — innovate-agent: approach confirmed against the contracts REF (size scale limits, default range, cadence); Decision Summary written
- [ ] 3. PLAN-SUPPLEMENT — plan-agent: this plan updated with research gaps; Inner Loop Refresh Note if sections changed (or "n/a — research clean")
- [ ] 4. PVL — vc-validate-agent: full V1-V7; validate-contract written per `.claude/skills/vc-validate-findings/references/example-validate-output.md` (Status / Gate / Plan updates applied / Execute-agent instructions / Test gates / High-risk pack / Backlog artifacts / Known gaps / Accepted by); then STOP for the owner
- [ ] 5. EXECUTE — only after the owner's "ENTER EXECUTE MODE" for Phase 07; all checklist items done; per-step test gates green
- [ ] 6. EVL — independent tester: all gates green; regression checked; EVL HANDOFF SUMMARY written
- [ ] 7. UPDATE PROCESS — phase report written, umbrella state updated, commit done; then STOP for the owner

**Validate-contract required before execute.** If step 4 (PVL) is unchecked or `## Validate Contract`
reads "(placeholder — vc-validate-agent writes this section before EXECUTE)", the orchestrator must
spawn vc-validate-agent first. A partial contract missing Plan updates applied / Execute-agent
instructions / Test gates is treated as a placeholder. This program is supervised: a written contract
is still not permission to execute.

---

## Touchpoints

- Created: the Phase 07 rows of `phase-blast-radius-registry.md` (listed under Blast Radius above).
- Edited by transfer, own lines only: `api/routers/pair_trading/__init__.py`, `api/scripts/seed_e2e_pair_trading.py`, `api/data/pair_trading/sources.json` (governance row), `api/tests/pair_trading/no_verdict.py`, `test_no_verdict_contract.py`, `web/lib/pair-trading/views.ts`, `web/components/pair-trading/SectionNav.tsx`, `web/app/pair-trading/pair/page.tsx`, `web/islands/entry.js`, `web/e2e/pair-trading-pair.spec.ts`, `web/playwright.config.ts` (one env name).
- Read only: `api/models/pair_trading/common.py`, `events.py`; `api/analytics/pair_trading/headlines.py`, `supply.py`; `api/data/pair_trading/universe.py`, `sources.py`, `identity.py`; `web/components/pair-trading/headlines/**`, `supply/**`; `web/lib/pair-trading/selection.ts`, `format-value-state.ts`; `api/data/cache.py` helpers; `api/scripts/snapshot_liqtide.py` (exit-code pattern).

---

## Public Contracts

- New: `GET /api/pair-trading/timeline`, `GET /api/pair-trading/evidence`; route `/pair-trading/timeline`; the evidence panel on `/pair-trading/pair`; env `PAIR_TRADING_GOVERNANCE_SPACES_PATH`; cache subtree `cache/pair_trading/governance/`; the one-shot `python -m api.scripts.pair_trading_collect_governance` and its launcher; reader `governance.py :: vote_events(coin_ids, start, end)` (REF 11.4).
- Unchanged: every existing route, response, page and env name; `/pairs`; `EventRecord`, the value envelope and the selection parameters; the Phase 05 and 06 endpoints, stores and components; the three existing guard tests.
- Compatibility: this is the last phase to hold `views.ts`, `SectionNav.tsx`, `entry.js` and the Pair page. After it the view list is closed at three; Phase 09 asserts that and adds no link.

---

## Verification Evidence

| Gate / Scenario | Strategy | Proves SPEC criterion |
|---|---|---|
| `test_timeline_compose.py` + `pair-trading-timeline.spec.ts`: catalyst-timeline scenario (seeded events of each kind, a month-precision event, an empty leg, a coin with no schedule source) | Fully-Automated | AC-17 |
| `test_timeline_router.py` agenda id parity + E2E agenda against the manifest | Fully-Automated | AC-17 (same events in a date-ordered list) |
| compose partition and coverage tests + E2E counts line | Fully-Automated | AC-17 (three counts; SPEC outcome 34) |
| `test_evidence.py`, `test_evidence_router.py` + `pair-trading-pair.spec.ts`: leg-evidence-panel scenario (one leg fully covered, one with no schedule and no headlines) | Fully-Automated | AC-9 |
| `test_governance_adapter.py`, `test_governance_store.py`, `test_governance_spaces.py`, `test_governance_events.py`, `test_governance_collect.py` | Fully-Automated | AC-17 (vote as open period); C-12; C-16 discipline for spaces |
| Owner-PC one-shot run, `-m integration` shape pin, real proposals for 3 or more universe coins on the Timeline | Hybrid | AC-17 real-source minimum (REF 11.2) |
| Owner-PC read of real market-wide rows in the market-wide band | Hybrid | AC-17 real-source minimum (REF 11.3) |
| `test_no_verdict_contract.py` additions, adapter projection test, vitest and E2E rendered-copy checks, existing guards | Fully-Automated | AC-19 (this phase's part) |
| compose and evidence failure cases (one producer failed, others intact, last good data dated) | Fully-Automated | AC-20 (this phase's sources) |
| `test_timeline_seed.py` (seed check fails when a designed state is removed) | Fully-Automated | AC-9, AC-17 (the seeded scenarios are really present) |
| E2E: exactly three section links; `pairs.spec.ts` unchanged | Fully-Automated | AC-1 regression; three-view rule |

Manual test for the owner after EVL: open `/pair-trading/timeline` over Tailscale with two legs chosen, one of which has no unlock schedule; read its stated reason; find a governance vote bar and open its link; find a market-wide row; compare three events in the chart with the list below it; open `/pair-trading/pair` and read each evidence category for both legs.

---

## Test Infra Improvement Notes

(none identified yet)

---

## Resume and Execution Handoff

- Selected plan file path: `process/features/pair-trading/active/pair-trading_16-11-26/phase-07-timeline_PLAN_16-11-26.md`
- Last completed step: not started (plan drafted 16-11-26)
- Validate-contract status: pending
- Supporting context files loaded: the umbrella plan; `pair-trading-contracts_REF_16-11-26.md`; `phase-blast-radius-registry.md`; `phase-01-identity_PLAN_16-11-26.md` (format); the frozen SPEC. To load at RESEARCH: `process/context/all-context.md`, `architecture.md`, `operating-instructions.md`, `north-star.md`, `decisions.md`, `data-sources/all-data-sources.md`, `tests/all-tests.md`, and the reports of phases 04, 05, 06, 08.
- Execute anchor: `process/features/pair-trading/active/pair-trading_16-11-26/phase-07-timeline_PLAN_16-11-26.md`
- Supporting phase files: `process/features/pair-trading/active/pair-trading_16-11-26/pair-trading-contracts_REF_16-11-26.md`, `process/features/pair-trading/active/pair-trading_16-11-26/phase-blast-radius-registry.md`, `process/features/pair-trading/active/pair-trading_16-11-26/pair-trading-umbrella_PLAN_16-11-26.md`
- Open items a fresh agent must check first: that phases 05 and 06 built the ids and coverage readers pinned in REF 11.4; the Snapshot approval; the map review.
- Next step: when phases 04, 05, 06 and 08 are VERIFIED and the owner opens Phase 07, spawn the research agent for RESEARCH (Step 0). Do not skip PVL; do not execute without the owner's "ENTER EXECUTE MODE" for Phase 07 (RIPER-5).

---

## Validate Contract

Written: see `## Validate Contract (Phase 07, 09-12-26)` at the end of this file. It supersedes Steps A, B, C, H and the Exit Gate above where they differ (CR-P07-1..5).

## Phase 07 Research Findings and Plan Supplement (09-12-26)

Source: owner research document "Pair Trading Phase 07 Timeline" (English translation, research block dated 2026-12-09), committed as written apart from the marker fills below. The research was done without repository access; every `[unverified]`, `AC-TBD` and "unverified path/script" marker is replaced here with a fact read on `main` `96121ac8` (09-12-26, read-only). Where the research conflicts with the repo or the owner's rules, the research text is kept and the row carries an `[RA-x]` tag pointing to "Repo alignment notes" at the end of this section. This supplement is input for INNOVATE and PVL; it does not change the checklist above, the REF or the registry, and it is not a validate-contract.

### 1. Scope per SPEC acceptance criteria

| SPEC acceptance criterion | Status | Built / Not built and substantiation |
|---|---|---|
| Shared time axis over conditions, headlines, snapshot-governance and supply (AC-17, SPEC outcomes 30-34; plan P07-1..P07-5; REF 11.4) `[RA-a][RA-i]` | **Built** | Complete reading composition via `GET /api/pair-trading/timeline` and multitrack SVG swim lanes on the Pair page. |
| Interactive zoom/pan, brush minimap, shared crosshair and inspection panel (AC-17 presentation detail; the SPEC requires the date-ordered list twin, plan P07-4, F4; zoom/brush/crosshair are research additions, not SPEC requirements) | **Built** | Anchor-bounded 1D clustering (26 px), sweep-line interval packing (0 overlaps), scroll pass-through, WCAG 2.5.7 click buttons and linked event table. |
| Missing data as named status + health indicator (AC-17 coverage rule, AC-2/AC-12 "missing is not zero", AC-20; plan P07-5, D3; REF 4) | **Built** | Dashed line + neutral shaded band with code from `PAIR_TRADING_CLOSED_CODES` (`api/data/supervisor_adapters.py:758`) and `<ChartStatus />` (`web/components/chart/ChartStatus`); never 0. |
| Neutral design and single CoinGecko attribution (AC-19, plan P07-10; umbrella F-7; REF 13, REF 16.4) `[RA-j]` | **Built** | Paper/Dusk neutral tokens without red/green judgment language; reuse of the single existing `<CoinGeckoAttribution />` (mounted once in `web/app/pair-trading/layout.tsx:34`, not on the Pair page itself). |
| New external collectors or Snapshot recollection `[RA-h]` | **Not built** | Reuse of Phase 04/05/06/08 caches; 0 new external calls/run and 0 s collector latency. |
| Trade verdicts, impact scores or selections (AC-19) | **Not built** | Strictly excluded under "Data, not verdicts" (no directional words, scores, or judgmental colors). |

### 2. External sources and burst audit

Phase 07 introduces **no new external source** (0 new hosts, 0 calls/run, 0 s latency against the 30-second wait limit) `[RA-h]`. Existing reused resources (verified exclusively via public docs, no API calls):

- **Snapshot Hub GraphQL (already collected in Phase 05b):** free and MIT open source ([FAQ](https://docs.snapshot.box/faq)); 100 req/min without key or 200,000 req/month with free key ([API Docs](https://docs.snapshot.box/tools/api), [Developer FAQ](https://docs.snapshot.box/faq/im-a-developer)); 1-based choices. Repo fact (replaces "skip-pagination cap [unverified]"): `api/data/pair_trading/headlines_json.py` sends one query `proposals(first: 50, where: {space_in: $spaces}, orderBy: "created", orderDirection: desc)` with no `skip` paging, for `SPACES = ("aave.eth", "uniswapgovernance.eth", "arbitrumfoundation.eth")` (owner final list 2026-12-09, Q-B4), every 300 s (`headlines_jobs.py`). Source row `snapshot-governance` (`sources.json`, phase 05) and budget row `hub.snapshot.org` (`budget_shares.json`) exist; REF 11.2 says Phase 07 reuses both.
- **CoinGecko Free Demo API (already collected in Phase 04/08):** 100 req/min on free demo account, as of Nov. 2026 ([Rate Limit FAQ](https://support.coingecko.com/articles/5125303456-what-is-the-rate-limit-for-Coingecko-api-public-plan)); visible source attribution + link required ([Attribution Guide](https://brand.coingecko.com/resources/attribution-guide)), no commercial rights on the Demo plan ([License FAQ](https://support.coingecko.com/articles/1043089972-what-are-the-differences-between-commercial-and-custom-licenses)), >=24 h cache refresh mentioned in the [API Terms](https://www.coingecko.com/en/api_terms). Repo budget: REF 16.2 (9,500 per UTC month, 50 per 60 s).
- **GitHub REST (not used in Phase 07; historical lesson):** 60 req/hour unauthenticated per IP and strict secondary limits ([GitHub Rate Limits](https://docs.github.com/rest/using-the-rest-api/rate-limits-for-the-rest-api)); secured by zero new collector calls in Phase 07.

### 3. Ordered implementation steps (TDD: failing test first)

Repo test commands (from this plan's Exit Gate and `web/package.json`: `"test": "vitest run"`, `"test:e2e": "node test-e2e.mjs"`): backend `uv run --project api pytest <files> -q`; web `pnpm --filter web test -- <filter>`; E2E `cd web && SCREENER_REFRESH_WORKER=0 pnpm test:e2e -- <spec names>` `[RA-c]`.

| Step | Failing test first | Touched files | Short test command |
|---|---|---|---|
| **1. Backend composer** | `api/tests/pair_trading/test_timeline_composer.py`: deterministic UTC sorting, mapping of 4 sources, absent source as code from `PAIR_TRADING_CLOSED_CODES` (never 0), `chart_health`, non-DPAPI seed (+ Windows-only skipif if needed). Plan name: `test_timeline_compose.py` (registry glob `test_timeline*.py` covers both) `[RA-i]` | `api/analytics/pair_trading/timeline.py` (new), `api/tests/pair_trading/test_timeline_composer.py` (new) | `uv run --project api pytest api/tests/pair_trading/test_timeline_composer.py -q` |
| **2. API route and guards** `[RA-g][RA-k]` | Route and schema tests for `GET /api/pair-trading/timeline` in `test_universe_router.py` (plus one guard rule in `test_freshness_coverage_guards.py` only if a DatasetSpec is added). Repo: router tests per module (`test_timeline_router.py`, `test_evidence_router.py`, plan E5); `test_universe_router.py::test_only_three_pair_trading_paths_exist` is a shared Phase 01 data-pinning assertion (registry, R-1); the guard lives at `api/tests/tooling_guards/test_freshness_coverage_guards.py` | Router path resolved: `api/routers/pair_trading/timeline.py` (new) + one import/include in `api/routers/pair_trading/__init__.py` (package; by transfer); `api/tests/pair_trading/test_universe_router.py`; optional `api/data/dataset_registry.py` and `api/tests/tooling_guards/test_freshness_coverage_guards.py` | `uv run --project api pytest api/tests/pair_trading/test_timeline_router.py api/tests/pair_trading/test_universe_router.py api/tests/tooling_guards/test_freshness_coverage_guards.py -q` |
| **3. Frontend layout engine** | Unit tests for anchor-bounded 1D clustering (26 px, no single-linkage chaining), sweep-line interval packing (0 overlaps) and gap segmentation `[RA-l]` | `web/components/pair-trading/timeline/layout.ts` (new), `web/components/pair-trading/timeline/__tests__/layout.test.ts` (new; path resolved: `__tests__/` beside the component is the repo convention, e.g. `web/components/pair-trading/supply/__tests__/`) | `pnpm --filter web test -- components/pair-trading/timeline/__tests__/layout` (script resolved: `vitest run`) |
| **4. Timeline UI components** `[RA-d][RA-i]` | Component tests for `<ChartStatus />`, Paper/Dusk tokens, zero own `<CoinGeckoAttribution />`, WCAG 2.5.7 click buttons, roving tabindex, Escape, and prefers-reduced-motion | `web/components/pair-trading/timeline/{types.ts,PairTimelineSection.tsx,TimelineSwimlanesSvg.tsx,TimelineBrushMinimap.tsx,TimelineInspectorDrawer.tsx,TimelineEventLedger.tsx}` (all new) | `pnpm --filter web test -- components/pair-trading/timeline` |
| **5. Pair page and E2E** `[RA-c][RA-e][RA-m]` | E2E tests for presets, brush/button zoom, orbit filter, cluster inspection, table sync, keyboard navigation, count === 1 on `<CoinGeckoAttribution />` and interactive axe scan | `web/app/pair-trading/pair/page.tsx` (grant; registry: held by 07 after 08), `web/e2e/pair-trading-timeline.spec.ts` (new), `web/e2e/pair-trading-pair.spec.ts` (registry: 07 is a holder; lines 153-154 are the "not built yet" assertions), plus a `testMatch` line in `web/playwright.config.ts` | `cd web && SCREENER_REFRESH_WORKER=0 pnpm test:e2e -- pair-trading-pair pair-trading-timeline` (research wrote `COMPARISON_E2E=1 npx --prefix web playwright test ...`) |

### 4. Rules F-1 through F-8 per step

The research's F-labels were guesses. Real numbering (umbrella `## Global Constraints` > "Freshness and platform rules for Phases 05-09", lines 333-340): **F-1** Registry (DatasetSpec, `serves_sections`), **F-2** Health (`chart_health`, `<ChartStatus />`, `dataVersion`, guard tests), **F-3** Storage (`cache.cache_root()`, atomic helpers), **F-4** Telemetry (status/heartbeat schemas, `PAIR_TRADING_CLOSED_CODES` via `sanitize_pair_trading_reason`), **F-5** Runtime (one collector per cache root, DPAPI same user, budget), **F-6** Data root (`SCREENER_DATA_ROOT`), **F-7** Web (Paper/Dusk, one attribution, REF 13 words, LF), **F-8** Owner rules. Each research row below carries its real rule(s) `[RA-b]`.

| Research rule (real rule) | Step 1 (Composer) | Step 2 (Route/Guards) | Steps 3-4 (Timeline UI) | Step 5 (Pair page and E2E) |
|---|---|---|---|---|
| **"F-1" DatasetSpec / collector reuse (real F-1 + F-5)** `[RA-k]` | Reads only Phase 04/05/06/08 caches; no new collector | One DatasetSpec only for disk cache; otherwise reuse `pair_trading_collector` | Reads API only | Runs with `PAIR_TRADING_COLLECTOR=0` |
| **"F-2" chart_health and `<ChartStatus />` (real F-2)** | Builds per lane + aggregated `chart_health` | Validates `chart_health` contract | Renders `<ChartStatus />` on new container | E2E verifies visibility with full and partial coverage |
| **"F-3" Paper/Dusk tokens and one attribution (real F-7)** | No color or verdict fields in API | n/a | Only Paper/Dusk tokens, neutral palette, no second `<CoinGeckoAttribution />` | E2E checks count === 1 for `<CoinGeckoAttribution />` |
| **"F-4" `cache.cache_root()` and atomic writes (real F-3 + F-6)** `[RA-n]` | Read via `cache.cache_root()`; any writes via sibling .tmp + fsync + os.replace | No write operations to live folders in tests | n/a | Preview only on data copy |
| **"F-5" `PAIR_TRADING_CLOSED_CODES` (real F-4)** | Only closed reason codes for missing/outdated data; never 0 | Schema test rejects unknown reason code | Shaded band shows closed code label | E2E test named missing state |
| **"F-6" Router and freshness monitors (real F-1 + F-2 guards)** | n/a | Route in `test_universe_router.py`; max. one line in `test_freshness_coverage_guards.py` if necessary | n/a | Full CI green on Linux and Windows |
| **"F-7 / F-8" Free tiers, LF and no verdicts (real F-7 + F-8, DPAPI part F-5)** | Synthetic non-DPAPI fixtures; no paid tiers or judgment language | `git ls-files --eol` confirms lf | WCAG 2.2 AA (2.5.7, 2.5.8, 1.4.11, 1.4.13) + prefers-reduced-motion | No narrowing of existing tests without owner consent |

### 5. Blast radius

File owners resolved from `phase-blast-radius-registry.md` ("Phase 07" rows and "Shared entry files"). Owner per file given in brackets.

**New files (created by Phase 07):**

- `api/analytics/pair_trading/timeline.py` and `api/tests/pair_trading/test_timeline_composer.py` [Phase 07 rows: `timeline.py`, `test_timeline*.py`]
- `web/components/pair-trading/timeline/{types.ts,layout.ts,PairTimelineSection.tsx,TimelineSwimlanesSvg.tsx,TimelineBrushMinimap.tsx,TimelineInspectorDrawer.tsx,TimelineEventLedger.tsx}` [Phase 07 row `web/components/pair-trading/timeline/**`]
- `web/components/pair-trading/timeline/__tests__/layout.test.ts` and `web/e2e/pair-trading-timeline.spec.ts` [Phase 07 rows]
- Not in the research list but in the Phase 07 rows: `api/models/pair_trading/timeline.py`, `api/routers/pair_trading/timeline.py`, `api/analytics/pair_trading/{governance,evidence}.py`, the governance adapter/store/map/one-shot, `web/app/pair-trading/timeline/page.tsx`, `web/components/pair-trading/evidence/**`, `web/islands/pair-trading-timeline.svelte`, `web/lib/{api,types}/pair-trading/timeline.ts` `[RA-h][RA-i]`

**Shared files with only own append rules:**

- `api/tests/pair_trading/test_universe_router.py` (only route entry for `/api/pair-trading/timeline`) [Phase 01 file; `test_only_three_pair_trading_paths_exist` is a sequential-holder pin, registry R-1] `[RA-g]`
- `api/tests/tooling_guards/test_freshness_coverage_guards.py` (optionally exactly one line, only with new DatasetSpec) [not in the Phase 07 rows: needs a grant] `[RA-k]`
- `process/features/pair-trading/active/pair-trading_16-11-26/phase-07-timeline_PLAN_16-11-26.md` (only file in the process-only PR)
- Also by transfer per registry: `api/tests/pair_trading/no_verdict.py`, `test_no_verdict_contract.py`, `api/scripts/seed_e2e_pair_trading.py`, `web/lib/pair-trading/views.ts`, `web/components/pair-trading/SectionNav.tsx`, `web/islands/entry.js`

**Shared files requiring owner grant:**

- `api/routers/pair_trading/__init__.py` (path resolved: the router is a package; one import and one `include_router`) [Phase 07 by transfer] `[RA-g]`
- `api/data/dataset_registry.py` (only if disk cache is selected via new DatasetSpec) [not in Phase 07 rows] `[RA-k]`
- `web/app/pair-trading/pair/page.tsx` (insertion of `<PairTimelineSection />` while retaining one `<CoinGeckoAttribution />`) [registry: 04 -> 08 -> 07; today it mounts `<ConditionsStrip />` and `<PairView />` only; the attribution is in `layout.tsx`] `[RA-i]`
- `web/e2e/pair-trading-pair.spec.ts` (lines 153-154: no "Timeline" nav link; `main [data-testid^="pt-evidence"]` count 0) [registry: 04 -> 08 -> 07; flipping these two lines is the planned Phase 07 change, not narrowing] `[RA-m]`
- `web/package.json` and lockfile (only if a new frontend or test package is added; resolved: `d3-scale ^4.0.2` and `layerchart ^2.5.0` are already present; Visx, `@axe-core/playwright`, `@gravity-ui/timeline`, ECharts are not) [no phase holds them; owner stop] `[RA-d][RA-e]`
- `web/playwright.config.ts` (`testMatch` line for the new spec) [registry grants Phase 07 one env name only] `[RA-c]`

### 6. Proposed contract amendments (proposal only, not in REF or registry)

- **CR-P07-1 - Composite read endpoint (`GET /api/pair-trading/timeline`):** combines headlines, snapshot governance, supply and conditions per `pair_id` (or `asset_a`/`asset_b`), `from`, `to` and optionally `lanes` under a single uniform `as_of` timestamp. `[RA-a]`
- **CR-P07-2 - Uniform event and gap envelope:** each item contains `id`, `lane`, `asset_leg` (A | B | pair), `kind` (point | interval | gap), `ts_start`, optionally `ts_end`, `title`, `source_url`, and for coverage gaps `reason_code` from `PAIR_TRADING_CLOSED_CODES`. `[RA-a]`
- **CR-P07-3 - Per-lane chart_health aggregation:** provides both an aggregated `chart_health` and a `lane_health` map so that one missing lane (e.g. no Snapshot space) does not block the remaining lanes. (Repo: per-row, per-kind `KindCoverage` already in plan D3; `chart_health` per F-2 is additive.)
- **CR-P07-4 - Snapshot governance interval read pin:** captures the Phase 05 fields read by Phase 07 (start, end, state, 1-based choices, quorum). Resolved against code: Phase 05b stores title, link, created, space id, `source_state`, `starts_at`, `ends_at`; choices, scores and quorum are not stored. `[RA-f]`
- **CR-P07-5 - Single attribution and URL window parameters:** confirms that `PairTimelineSection` does not render its own `<CoinGeckoAttribution />` and optionally keeps `tl_from`, `tl_to` and `tl_lanes` in the URL query. `[RA-o]`

### 7. Local preview, process-only PR and merge aftercare

- **Preview on owner's PC (data copy only):** copy the local data folder to a temporary preview folder, point the cache environment variable to that copy (resolved per F-6: `SCREENER_CACHE_ROOT`, or `SCREENER_DATA_ROOT` whose `cache` subfolder is used; live root `C:\Users\jamir\AppData\Local\my_site\data\cache`), start the API at 100.112.66.11:8150 with `SCREENER_REFRESH_WORKER=0` and `PAIR_TRADING_COLLECTOR=0`, and start the web app at 100.112.66.11:3150 pointed at http://100.112.66.11:8150.
- **Process-only PR:** branch `claude/pair-trading-p07-timeline` from `main` `96121ac8`; markers replaced in this section; `git ls-files --eol` checked for LF on this plan file; only this path committed, pushed, PR opened.
- **Owner step after merge of the later implementation PR:** restart the live API so that `GET /api/pair-trading/timeline` is picked up. `[RA-p]`

### 8. Owner questions with recommended option

| # | Ask | Options | Recommended option |
|---|---|---|---|
| **Q1** `[RA-a]` | **Backend composition endpoint vs. client-side fan-out:** may Phase 07 add one read endpoint `GET /api/pair-trading/timeline` (CR-P07-1), or must the browser fetch and merge 4 separate endpoints? | **A:** on-the-fly composition endpoint (0 new collectors). **B:** client-side fan-out over 4 endpoints. | **A** - one consistent `as_of`, central `chart_health`/`PAIR_TRADING_CLOSED_CODES` validation, simpler contract tests. (Already pinned in REF 10 and plan E2, with REF 10's parameters.) |
| **Q2** `[RA-d]` | **Render layer and dependencies:** hybrid custom SVG swim lanes + D3/Visx scales (synced with the existing conditions chart), or a canvas timeline package? | **A:** custom SVG swim lanes with anchor-bounded clustering + existing conditions graph. **B:** new canvas package (`@gravity-ui/timeline` or ECharts). | **A** - full Paper/Dusk control, native WCAG 2.2 accessibility, <0.35 ms/frame layout without a heavy dependency. Repo: only with the already-installed `d3-scale` / `layerchart`; Visx is a new dependency. |
| **Q3** `[RA-k]` | **On-the-fly composition vs. disk cache:** compose in memory from the existing cache files, or write an own DatasetSpec cache? | **A:** read on the fly from existing `cache.cache_root()` files. **B:** new DatasetSpec + atomic disk cache. | **A** - minimal blast radius, no double freshness state. Repo: the Entry Gate still requires listing `/pair-trading/timeline` in `serves_sections` of the read specs (see Q9). |
| **Q4** `[RA-i][RA-m]` | **Owner grant on shared files and "not built yet" tests:** grant edits to `web/app/pair-trading/pair/page.tsx`, the Pair router and placeholder assertions in `web/e2e/pair-trading-pair.spec.ts`? | **A:** grant for the implementation PR. **B:** build behind a temporary subroute first. | **A** - no orphan routes; E2E covers the real page. Repo: registry already gives 07 these files; see Q7 for the view placement. |
| **Q5** `[RA-o]` | **URL synchronization of window and filters (CR-P07-5):** keep `tl_from`/`tl_to` and lane filters in the URL? | **A:** `history.replaceState`, shareable windows. **B:** component state only. | **A** - shareable, repeatable windows without history clutter. |
| **Q6** `[RA-p]` | **DPAPI seed policy in CI and live API restart:** synthetic non-DPAPI fixtures (with `skipif(sys.platform != "win32")` for an optional Windows seed) and the live restart as owner step after merge? | **A:** synthetic fixtures + Windows skip + restart after merge. **B:** keep dependency on the local Windows seed. | **A** - Linux CI stays green; the route goes live right after merge. |

New owner questions from the repo alignment:

| # | Ask | Options | Recommended option |
|---|---|---|---|
| **Q7** `[RA-i]` | **Where does the timeline live?** The research puts it as a section on the Pair page; the SPEC (outcomes 30-34, AC-17), REF 10 and this plan make Timeline the third view `/pair-trading/timeline` and put only the leg-limited `dated_events` strip in the Pair evidence panel (AC-9). | **A:** keep the plan: Timeline view + evidence panel on Pair. **B:** timeline section on Pair only (SPEC change). | **A** - no SPEC change; the research's interaction design applies to the Timeline view and the leg strip. |
| **Q8** `[RA-h][RA-f]` | **Governance source:** the plan builds its own adapter/store/one-shot and map; Phase 05b already collects Snapshot proposals (3 spaces, no choices/totals). | **A:** `vote_events` reads the 05b `headline_store` Snapshot items + a reviewed coin-to-space map; no choice/total detail (plan B, C3 dropped/reduced). **B:** keep the plan's own governance collector (second query on the shared row and budget). | **A** - matches REF 11.2 "no second row, no second share" and the research's 0 new calls; needs a REF 11.2/registry amendment at PVL. Check that 3 universe coins map to the 3 spaces (REF 11.2 minimum). |
| **Q9** `[RA-k][RA-c]` | **Grants outside the Phase 07 rows:** `api/data/dataset_registry.py` (`serves_sections` += `/pair-trading/timeline`, Entry Gate F-1), `api/tests/tooling_guards/test_freshness_coverage_guards.py`, and one `testMatch` line in `web/playwright.config.ts` (the spec is not collected otherwise). | **A:** grant these lines. **B:** no grant. | **A** - without the `testMatch` line the new E2E spec never runs; without `serves_sections` F-1 fails. |
| **Q10** `[RA-e]` | **Accessibility scan dependency:** `@axe-core/playwright` is new. | **A:** keyboard/role assertions only, no new package. **B:** add `@axe-core/playwright` (dev dependency). | **A** - Global Constraints: no new dependency without an owner stop; revisit if the owner wants automated axe. |

### Repo alignment notes

- **[RA-a] Endpoint and envelope vs REF 10 / 11.4 (CR-P07-1/2).** REF 10 already pins `GET /timeline?start=&end=&long=&short=&narr=` and `GET /evidence?long=&short=`; the research's `pair_id`/`asset_a`/`asset_b`/`from`/`to`/`lanes` parameters differ. REF 11.4 pins `EventRecord` (frozen, Phase 01: `kind` in unlock | listing | delisting | governance-vote | market-wide; `start`/`end`; `date_precision`; `announced_at`/`scheduled_for`/`observed_at`; `size`/`size_measure`; `revision`; `prov`); plan E1 pins `TimelineResponse`/`TimelineRow`/`TimelineEvent`. CR-P07-2's `asset_leg`, `kind: point|interval|gap`, `ts_start`/`ts_end`, `source_url` conflict: legs are `TimelineRow.pinned`, gaps are `KindCoverage` (plan D3), titles/links are looked up by id. Recommendation: withdraw CR-P07-1/2 as new contracts and express the research's UI on the pinned shapes; `lanes` filtering and a response `as_of` can be proposed as additive CRs at PVL.
- **[RA-b] F-rule numbering.** Research F-labels re-mapped in section 4 (research F-3 = real F-7, F-4 = F-3/F-6, F-5 = F-4, F-6 = F-1/F-2 guards, F-7/F-8 = F-7/F-8 + F-5).
- **[RA-c] Test commands.** Repo uses `uv run --project api pytest`, `pnpm --filter web test` (vitest run) and `pnpm test:e2e` (`node test-e2e.mjs`). `web/playwright.config.ts` collects an explicit `testMatch` list (pair-trading screen, pair, supply, headlines); `pair-trading-timeline.spec.ts` is not in it, so the new spec needs one `testMatch` entry, a line the registry does not grant (it grants one env name) -> Q9. `COMPARISON_E2E` is not the Pair Trading switch (only deleted for the D18 run in `test-e2e.mjs`).
- **[RA-d] Visx / D3.** `web/package.json` has `d3-scale ^4.0.2` and `layerchart ^2.5.0` (Svelte islands; plan F2 uses `web/islands/pair-trading-timeline.svelte`). Visx (React) and any canvas timeline package are new web dependencies = owner stop (Global Constraints, F-8; plan Blast Radius "No new dependency"). Q2 option A is acceptable only with existing packages.
- **[RA-e] `@axe-core/playwright`** is not in `web/package.json`: a new dependency = owner stop -> Q10.
- **[RA-f] Snapshot fields stored.** `headlines_json.py` asks for `id title space { id } created start end state link` and stores metadata only (title, link, time, space id, `source_state`, `starts_at`, `ends_at`; REF 11.1 05b: no body, ratings dropped). Choices, vote totals, scores and quorum are not requested or stored, so CR-P07-4's "1-based choices, quorum" and plan B2/C3 "choice labels, vote totals" cannot be read from Phase 05 data.
- **[RA-g] Router path.** `api/routers/pair_trading/` is a package (`universe`, `collection`, `screen`, `pair`, `headlines`, `supply`, `conditions`); the new module is `api/routers/pair_trading/timeline.py` + one include in `__init__.py`, not `api/routers/pair_trading.py`. Route tests go in own files (plan E5); `test_universe_router.py` only gets the sequential-holder path-list line.
- **[RA-h] "No new collector" vs the plan.** The plan (Steps A, B, H; REF 11.2) has Phase 07 build a governance adapter, store, one-shot and scheduled task on `hub.snapshot.org`. Since 05b (CR-P05-11, Q-B12 G-b) the source row and budget row are Phase 05's and REF 11.2 says Phase 07 reuses both and PVL reconciles. The research's "0 new calls" is achievable only under Q8 A.
- **[RA-i] View placement and lanes.** SPEC AC-17 / outcomes 30-34 and REF 10 make Timeline a separate third view; the research's `PairTimelineSection` on the Pair page matches only the `dated_events` block of `/evidence` (AC-9). "Conditions" is not an `EventRecord` kind (Phase 08 conditions are a strip of dated numbers, not events); a conditions lane would need a REF 11.4 change -> Q7.
- **[RA-j] Attribution.** `<CoinGeckoAttribution />` is mounted once in `web/app/pair-trading/layout.tsx`, so count === 1 holds on every section page as long as no timeline component mounts one.
- **[RA-k] DatasetSpec.** `dataset_registry.py` has `pair_trading_collector` and `pair_trading_supply_archive` with `serves_sections=("/pair-trading", "/pair-trading/pair")`. The Entry Gate (F-1 line) requires the timeline endpoint to be listed in `serves_sections` of the specs it reads, so Q3 option A still edits `dataset_registry.py` (and possibly the guard at `api/tests/tooling_guards/test_freshness_coverage_guards.py`), files outside the Phase 07 rows -> Q9.
- **[RA-l] Web computes nothing (C-10, REF 10).** Layout packing and clustering in `layout.ts` are display geometry and may stay in TypeScript; `draw_scale`, counts and coverage stay server-side (plan D4, D5).
- **[RA-m] "Not built yet" assertions.** `web/e2e/pair-trading-pair.spec.ts:153` (no "Timeline" nav link) and `:154` (`main [data-testid^="pt-evidence"]` count 0) must flip in Phase 07; this is the registry-granted change, not narrowing. Phase 06 already uses `pt-evidence-block` and `pt-evidence-treasury-*` (`web/components/pair-trading/supply/EvidenceBlock.tsx`, coin drawer); new evidence-panel test ids must not reuse that prefix ambiguously.
- **[RA-n] Atomic writes.** F-3 forbids raw `os.replace(` and `.to_parquet(`; any write uses `cache._atomic_write_json` / `_atomic_to_parquet` / `_replace_atomic`, not a hand-written .tmp + fsync + os.replace.
- **[RA-o] URL parameters.** `web/lib/pair-trading/selection.ts` is frozen (contract owner only); `tl_from`/`tl_to`/`tl_lanes` must be page-local params of the Timeline view, not selection params.
- **[RA-p] Live restart.** Per the owner standing permissions the live checkout is updated only by `scripts/pc-sync/sync-main.ps1`, which restarts the API after a successful step; agents never restart it. The research's restart step stays an owner step.

### Cited work (only sources cited in this section)

- Snapshot API: https://docs.snapshot.box/tools/api
- Snapshot, I'm a developer: https://docs.snapshot.box/faq/im-a-developer
- Snapshot FAQ: https://docs.snapshot.box/faq
- CoinGecko public plan rate limit: https://support.coingecko.com/articles/5125303456-what-is-the-rate-limit-for-Coingecko-api-public-plan
- CoinGecko attribution guide: https://brand.coingecko.com/resources/attribution-guide
- CoinGecko API terms: https://www.coingecko.com/en/api_terms
- CoinGecko commercial vs custom licenses: https://support.coingecko.com/articles/1043089972-what-are-the-differences-between-commercial-and-custom-licenses
- GitHub REST rate limits: https://docs.github.com/rest/using-the-rest-api/rate-limits-for-the-rest-api

## Phase 07 Owner Answers, Contract Changes and Reconciled Steps (09-12-26)

### Owner answers (2026-12-09)

- Q1 A: composite endpoints as pinned in REF 10 / 11.4; CR-P07-1/2 of the research reconciled to the pinned shape, extended only by `kinds=` and `chart_health`.
- Q2 A: custom SVG swim lanes with installed packages only (`d3-scale`, `layerchart`); no new dependency.
- Q3 A: compose in memory from existing caches; no DatasetSpec or cache of its own.
- Q4 A: grants for the Pair page, router `__init__`, and narrowing the stale "not built yet" assertions to what stays unbuilt (the same spec asserts the new element exists).
- Q5 A: window and lane filters in the URL as Timeline view params (`tl_from`, `tl_to`, `tl_lanes`; CR-P07-6); `selection.ts` not edited.
- Q6 A: synthetic non-DPAPI fixtures; live API restart after merge by Main with owner approval (through `scripts/pc-sync/sync-main.ps1`).
- Q7 A: Timeline is its own third view; the Pair page gets only the two-leg `dated_events` strip inside its evidence panel.
- Q8 A: governance from Phase 05b stored Snapshot metadata (title, state, start, end, link, created) + reviewed coin-to-space map `aave`, `uniswap`, `arbitrum`; no choices, quorum or totals.
- Q9 A: grants for the `testMatch` line in `web/playwright.config.ts`, the `serves_sections` edit in `api/data/dataset_registry.py`, and one freshness-guard line per guard only if tripped.
- Q10 A: no axe package; keyboard and role checks.

### Contract changes (Phase 07 PVL as contract owner)

CR-P07-1..CR-P07-5 written to REF 10, 11.2 and 15 and to the registry "Phase 07" section (see REF 15 for the text). Supplement section 6's research CR-P07-1..5 are superseded by these numbers. Consequences for the original checklist: Step A reduced to the reviewed map (no Snapshot data call, no PAUSE for approval); Step B dropped; Step C reads `headline_store`; Step H reduced to owner-PC verification (no launcher, no scheduled task, no H3 hard stop); C3 `vote_detail` keeps title, link, state word and period only; `TimelineEvent.detail` carries no choices or totals.

### Owner decision 2026-12-10: research UI design adopted in full (CR-P07-6)

The Timeline view uses the research's interaction design entirely; placement stays Q7 (own third view `/pair-trading/timeline`), no new dependency (React SVG with `d3-scale` only; `layerchart` stays available, the Svelte island of checklist F2 is dropped).

- Four swim lanes on one shared time axis with a shared crosshair: **conditions context** (Phase 08 figures from `conditions.build_conditions("1d", now)` embedded unchanged as `TimelineResponse.conditions_context`; dated values at their own times; anything the producer does not carry is "not covered", never drawn as 0), **headlines** (kinds `listing`, `delisting`, `market-wide`), **governance** (`governance-vote`, drawn as its open period), **supply** (`unlock`). Inside each lane one sub-row per coin, pinned long then short first (AC-17 "one row per coin" holds per lane); kind and date basis by shape and outline as checklist F2.
- Anchor-bounded 1D clustering (26 px, no single-linkage chaining) and sweep-line interval packing (0 overlaps) in `layout.ts` (display geometry only, C-10).
- Brush minimap with click-to-move; window presets 7D / 30D / 90D / 180D / All; `<` / `>` pan, `+` / `−` zoom and Reset buttons (WCAG 2.5.7 single-click alternatives to dragging).
- Inspector drawer on click: title (source text), source link, provenance (`source_id`, `observed_at`, `fetched_at`), date basis, size with measure; dismissable by Escape, focus returns to the mark.
- Linked event ledger table (the data oracle, replaces the plain Agenda of F4 and keeps its role as the accessible twin): same event ids as the marks, date order, row <-> mark selection sync both ways.
- Roving tabindex across marks (Arrow/Home/End), Escape, `prefers-reduced-motion`, focus visible, 24 px targets.
- Gaps: dashed line + neutral shaded band with the closed-code label (`PAIR_TRADING_CLOSED_CODES` / `ValueState` wording), never 0.
- Paper/Dusk neutral tokens only, no verdict colours; `<ChartStatus />` on the container; window + lane filters in the URL as Timeline params `tl_from`, `tl_to`, `tl_lanes` (Q5; mapped to API `start`, `end`, `kinds`).
- Components (`web/components/pair-trading/timeline/`): `types.ts`, `layout.ts`, `TimelineSection.tsx` (the research's `PairTimelineSection`, renamed for the view), `TimelineSwimlanesSvg.tsx`, `TimelineBrushMinimap.tsx`, `TimelineInspectorDrawer.tsx`, `TimelineEventLedger.tsx`.
- Pair page: the evidence panel's two-leg `dated_events` strip reuses `TimelineSwimlanesSvg` in a compact prop mode (legs only, no minimap, no presets) plus its ledger rows.

### Reconciled ordered steps (TDD: failing test first; one list, supersedes supplement section 3 and checklist A-H)

Commands from repo root of the task worktree. `PT=api/tests/pair_trading`.

1. **Baseline (Step 0.7).** Record on the branch base: `UV_FROZEN=1 uv run --project api pytest api/tests/pair_trading -q` (expect 1605 passed / 1 known as of 05b EVL), `pnpm --filter web test` (expect 976 passed / 102 files), `pnpm --filter web exec tsc --noEmit --incremental false`, `cd web && pnpm build:islands`. Save counts in the report before any edit.
2. **Space map.** Test `$PT/test_governance_spaces.py` first: map space set == `headlines_json.SPACES` == `snapshot-governance` source tags in `headline_tag_rules.json`; keys are `identity.json` coin ids; unverified or missing coin -> no space + "no governance source for this coin"; malformed row fails naming the coin; duplicate space id fails; `PAIR_TRADING_GOVERNANCE_SPACES_PATH` honoured when set after import. Then `api/data/pair_trading/governance_spaces.json` (status `reviewed`, method `owner-check`, ref "owner Q-B4 + Q8 2026-12-09"; three rows) and the reader in `api/analytics/pair_trading/governance.py` (`load_spaces`, `space_for`, `governance_state`). Fixture `$PT/fixtures/governance/spaces.json` (verified, unverified, two-space, no-row). Run `uv run --project api pytest $PT/test_governance_spaces.py -q`.
3. **`vote_events` + `vote_coverage`.** Test `$PT/test_governance_events.py` first with synthetic `headline_store` items written through `headline_store.append` under `isolated_cache` (no DPAPI, no network): period edges, a vote straddling `start`, an open vote (`observed_at` null), a moved period across two fetches, unmapped coin -> no event + stated coverage, covered span = max(first ok run, now-90 d)..last ok run, a failed last run -> last good events + `source-unavailable` with its date, a non-Snapshot `protocol` item ignored. Then implement in `governance.py` reading `headline_store.read(lane="protocol")` and `headline_store.runs("snapshot-governance")`. Run that file.
4. **Compose.** Test `$PT/test_timeline_compose.py` first (all D7 cases, plus `kinds=` filter changes rows and counts but never drops legs, one producer raising -> that kind `source-unavailable` and others intact, `chart_health` aggregate + per kind, `conditions_context` equal to `conditions.build_conditions("1d", now)` output and its failure marking only the context lane). Implement `api/analytics/pair_trading/timeline.py :: compose(start, end, long, short, narr, kinds)` reading only `headlines.announcement_events`, `announcement_coverage`, `supply.unlock_events`, `schedule_coverage`, `governance.vote_events`, `vote_coverage`, `conditions.build_conditions`. Reason codes only from `PAIR_TRADING_CLOSED_CODES` / `ValueState`; never 0. Run.
5. **Evidence.** Test `$PT/test_evidence.py` first (D7 evidence cases, equality with `supply.unlocks/evidence` and `headlines.feed` output). Implement `evidence.py :: leg_evidence`. Run.
6. **Models, router, gates.** Tests first: `$PT/test_timeline_router.py`, `$PT/test_evidence_router.py` (E5 list + `kinds` 422 on unknown kind + `chart_health` present), additions in `no_verdict.py` / `test_no_verdict_contract.py` (models, seeded requests, `title` and `source_state` as source text; planted-word red check), R-1 path line in `test_universe_router.py`. Then `api/models/pair_trading/timeline.py`, `api/routers/pair_trading/timeline.py`, one import + include in `api/routers/pair_trading/__init__.py`, `serves_sections += "/pair-trading/timeline"` on the two specs in `api/data/dataset_registry.py`. Run `uv run --project api pytest $PT/test_timeline_router.py $PT/test_evidence_router.py $PT/test_no_verdict_contract.py $PT/test_universe_router.py api/tests/tooling_guards -q`; add one guard line only if it fails on the new router.
7. **Web types, client, layout geometry.** Vitest first: `web/components/pair-trading/timeline/__tests__/layout.test.ts` (anchor-bounded 26 px clustering without chaining on a chain of marks 20 px apart, sweep-line packing with 0 overlaps on a dense interval set, gap segments from `KindCoverage`, preset windows 7D/30D/90D/180D/All, pan/zoom step math, clamping at the data span); display geometry only, no counts/coverage/`draw_scale` computed (C-10). Then `web/lib/types/pair-trading/timeline.ts`, `web/lib/api/pair-trading/timeline.ts`, `web/components/pair-trading/timeline/{types.ts,layout.ts}` (scales via installed `d3-scale`). Run `pnpm --filter web test -- components/pair-trading/timeline`.
8. **Timeline view (CR-P07-6).** Vitest first in `web/components/pair-trading/timeline/__tests__/`: four lanes in order with sub-rows per coin, legs pinned; shared crosshair; each shape/outline branch; month/quarter spans; cluster badge opens inspector listing members; brush click-to-move; preset, pan, zoom and Reset buttons change the window with single clicks; inspector shows title (`data-source-text`), source link, provenance; ledger ids == mark ids, date order, row click selects mark and mark click highlights row; gap band with closed-code label and no 0; `<ChartStatus />` on the container; zero `CoinGeckoAttribution` inside timeline/evidence components; every mark a `<button>` with accessible name (kind in words, date, coin), roving tabindex + Arrow/Home/End, Escape closes the drawer and returns focus, `prefers-reduced-motion` disables transitions, 24x24 px targets, no colour-only meaning; rendered-copy forbidden-word check. Then `TimelineSection.tsx`, `TimelineSwimlanesSvg.tsx` (with `compact` mode), `TimelineBrushMinimap.tsx`, `TimelineInspectorDrawer.tsx`, `TimelineEventLedger.tsx`, `web/app/pair-trading/timeline/page.tsx`, `views.ts` + `SectionNav.tsx` third link; `tl_from`/`tl_to`/`tl_lanes` read/written by the page with `history.replaceState`, legs via `usePairSelection()` read-only. Styles append-only in `pair-trading.css` with Paper/Dusk tokens. No Svelte island, no `entry.js` edit. Run vitest for the folder and `pnpm --filter web exec tsc --noEmit --incremental false`.
9. **Evidence panel on Pair.** Vitest first (five blocks per leg, each empty reason, `dated_events` rendered by `TimelineSwimlanesSvg compact` + ledger rows for the two legs, link to Timeline keeps selection; test ids `pt-leg-evidence-*`, not the Phase 06 `pt-evidence-block` prefix). Then `web/components/pair-trading/evidence/**` and one mount in `web/app/pair-trading/pair/page.tsx`. Run vitest for the folder.
10. **Seed + E2E.** `$PT/test_timeline_seed.py` first (`check()` fails when each designed state is removed). Then `api/scripts/pair_trading_seed/timeline.py` (writes synthetic 05b-shaped Snapshot items via `headline_store.append` and the fixture map; relies on the Phase 05/06/08 seeds; real `compose`/`leg_evidence`; manifest includes a dense cluster and an overlapping-interval set) + one call in `api/scripts/seed_e2e_pair_trading.py`. `web/playwright.config.ts`: env `PAIR_TRADING_GOVERNANCE_SPACES_PATH` in `apiEnv` + `"pair-trading-timeline.spec.ts"` in `testMatch`. `web/e2e/pair-trading-timeline.spec.ts` (G3 + four lanes; presets, brush click, pan/zoom/Reset buttons; cluster inspection; ledger <-> mark sync; lane filter and window survive reload via `tl_*` params; keyboard: Tab reaches the first mark, Arrow moves, Enter opens drawer, Escape closes and returns focus; `getByRole` checks; gap band label present; `Powered by CoinGecko` count 1; no forbidden word). `web/e2e/pair-trading-pair.spec.ts`: lines 153-154 narrowed (nav "Timeline" count 1; `pt-leg-evidence` panel present with the compact strip; the `pt-events` placeholder assertion kept only if still unbuilt) + G4 scenarios. Run `cd web && COMPARISON_E2E=1 SCREENER_REFRESH_WORKER=0 pnpm test:e2e -- pair-trading-timeline pair-trading-pair`.
11. **Exit gates** (below), preview, owner check, owner-PC real minimums (REF 11.2, 11.3).

## Validate Contract (Phase 07, 09-12-26)

Status: written by the Phase 07 PVL (independent, against `main` `96121ac8`, branch `claude/pair-trading-p07-timeline`). Plan updates applied: owner answers Q1-Q10 (09-12-26) and the owner UI decision (10-12-26), CR-P07-1..6 (REF 10, 11.2, 15; registry Phase 07), reconciled step list above.

Acceptance added by CR-P07-6 (on top of P07-1..P07-12): P07-13 four lanes (conditions context, headlines, governance, supply) on one axis with shared crosshair; P07-14 clustering 26 px without chaining and 0 interval overlaps (layout vitest); P07-15 brush click-to-move, presets 7D/30D/90D/180D/All, pan/zoom/Reset as single clicks (vitest + E2E); P07-16 inspector drawer with source link and provenance, Escape returns focus; P07-17 ledger ids == mark ids with two-way sync; P07-18 gaps as dashed line + neutral band with closed-code label, never 0; P07-19 `tl_from`/`tl_to`/`tl_lanes` survive reload; P07-20 Pair evidence strip uses the same `TimelineSwimlanesSvg` in compact mode.

### Checks

- Steps concrete: every step names files, the failing test and the command. PASS.
- F-1 (registry): no own DatasetSpec; `serves_sections` += `/pair-trading/timeline` on `pair_trading_collector` and `pair_trading_supply_archive` (granted Q9). PASS.
- F-2 (health): `chart_health` on `/timeline` and `/evidence`; `<ChartStatus />` (`web/components/chart/ChartStatus.tsx`) on the Timeline container; guard tests run at step 6. PASS.
- F-3 (storage): no write by Phase 07 outside tests/seed; seed writes through `headline_store.append` (existing atomic writer). No raw `os.replace(`/`.to_parquet(`. PASS.
- F-4 (telemetry): reasons only `PAIR_TRADING_CLOSED_CODES`/`ValueState`; no new status file. PASS.
- F-5 (runtime): no collector, job, source row or budget row change; no DPAPI in tests (synthetic fixtures). Burst-per-run check not needed; gate 9 proves the job files are unchanged. PASS.
- F-6 (data root): reads via `cache.cache_root()` through existing stores; preview on a data copy. PASS.
- F-7 (web): Paper/Dusk tokens only; one `CoinGeckoAttribution` (in `layout.tsx`, none in Phase 07 components, E2E count 1); REF 13 word lists; LF. PASS.
- F-8 (owner rules): no new dependency (Q2, Q10); grants Q4/Q9 recorded; no push to `main`. PASS.
- No-verdict: no outcome/score/position field; `source_state` and proposal titles shown verbatim as source text (excluded from the word check, included in the planted-label red test); lane labels are plain category names (`conditions context`, `headlines`, `governance`, `supply`) and kind names in words; conditions context shows Phase 08 numbers only (no state name, as REF 10 row 08); one neutral colour, shape and outline carry kind and date basis, never red/green or a colour scale on size or state; gap bands neutral grey. PASS.
- Named missing states: "no governance source for this coin", "no unlock schedule in the source", "not covered" with span, collection gap with dates, `source-unavailable` with date, "size unavailable", per-block evidence reasons. Never 0 or blank. PASS.
- WCAG 2.2 AA (research): 2.1.1 keyboard, 2.4.7/2.4.11 focus visible, 2.5.7 dragging alternative (buttons for zoom/pan), 2.5.8 target 24 px, 1.4.1 no colour only, 1.4.11 non-text contrast, 1.4.13 inspector dismissable by Escape, 2.3.3 reduced motion, 1.1.1 Agenda text twin. Checked by vitest + E2E keyboard/role assertions (no axe, Q10). PASS.
- E2E switch: `web/e2e/fixture-config.ts` requires exactly one of `COMPARISON_E2E=1` / `D18_E2E=1` and throws otherwise; `test-e2e.mjs` sets neither for the standard run. So the Pair Trading E2E switch IS `COMPARISON_E2E=1` (as Phase 05 ran it); supplement RA-c was wrong and the Exit Gate E2E command above lacked it. Fixed in the gates below.
- Universe minimum (REF 11.2): exactly 3 mapped coins, so all three must be in the live universe and have a stored proposal; verified only on the owner PC.

### Findings

- PVL7-1 (Medium, fixed here): E2E commands lacked `COMPARISON_E2E=1`.
- PVL7-2 (Medium, fixed here): plan Steps A/B/H built a second Snapshot collector; dropped (CR-P07-3), registry rows reduced.
- PVL7-3 (Medium, fixed here): research endpoint/envelope differed from REF 10/11.4; reconciled (CR-P07-1/2), `kinds=` and `chart_health` added.
- PVL7-4 (Low, fixed here): governance coverage must be bounded by 05b retention (90 d) and the 50-newest query page; stated in REF 11.2 and step 3.
- PVL7-5 (Low, fixed here): new evidence test ids must not reuse Phase 06's `pt-evidence-block` prefix; use `pt-leg-evidence-*`.
- PVL7-6 (Low, owner item): REF 11.2 minimum of 3 coins has zero slack; if any of aave/uniswap/arbitrum leaves the universe or has no stored proposal, Phase 07 stays 🧪 TESTING.
- PVL7-7 (Info, owner 10-12-26): conditions context lane added as lane, not as an `EventRecord` kind: `conditions_context` embeds `build_conditions("1d")` unchanged (CR-P07-6); it cannot show history the producer does not carry (stated "not covered").
- PVL7-8 (Low, fixed here): the UI needs `web/app/pair-trading/pair-trading.css` append-only lane styles; added to the registry grant row (05 released the file 09-12-26). The Svelte island and `entry.js` edit are dropped (React SVG components per research).

### Execute-agent instructions

Follow the reconciled step list in order, failing test first; touch only the registry "Phase 07" rows and grants; do not edit `selection.ts`, `common.py`, `events.py`, Phase 05/06 analytics/stores/components, `headlines_json.py`, `headlines_jobs.py`, `collector_jobs.py`, `sources.json`, `budget_shares.json`, `package.json` or lockfiles. Stop and report on any needed file outside the list.

### Ordered gates (run once after the last edit, from the worktree root)

1. `UV_FROZEN=1 uv run --project api pytest api/tests/pair_trading -q` - no failure beyond baseline 1605 passed / 1 known (05b EVL); new tests added.
2. `UV_FROZEN=1 uv run --project api pytest api/tests/tooling_guards -q` - green.
3. `UV_FROZEN=1 uv run --project api pytest api/ -q` - no failure beyond the saved baseline.
4. `pnpm --filter web test` - no failure beyond baseline 976 passed / 102 files; new tests added.
5. `pnpm --filter web exec tsc --noEmit --incremental false` - exit 0.
6. `cd web && pnpm build:islands` - exit 0 (no new island; proves existing islands unaffected).
7. `cd web && COMPARISON_E2E=1 SCREENER_REFRESH_WORKER=0 pnpm test:e2e -- pair-trading-timeline pair-trading-pair pair-trading-screen pair-trading-headlines pair-trading-supply pairs` - all pass; `pairs.spec.ts` unmodified.
8. `git diff --stat 96121ac8..HEAD -- api/routers/pairs.py web/app/pairs web/components/pairs api/analytics/attention api/data/attention api/models/pair_trading/common.py api/models/pair_trading/events.py web/lib/pair-trading/selection.ts api/data/cache/perp .github web/package.json pnpm-lock.yaml` - empty.
9. `git diff --stat 96121ac8..HEAD -- api/data/pair_trading/collector_jobs.py api/data/pair_trading/headlines_jobs.py api/data/pair_trading/headlines_json.py api/data/pair_trading/sources.json api/data/pair_trading/budget_shares.json api/analytics/pair_trading/headlines.py api/analytics/pair_trading/supply.py` - empty (no collector change; else a burst-per-run check is required before merge).
10. `git ls-files --eol <changed files>` - all `i/lf`.
11. Preview on a data copy: copy `C:\Users\jamir\AppData\Local\my_site\data` to a temp folder, set `SCREENER_DATA_ROOT` to it, start API on `100.112.66.11:8150` with `SCREENER_REFRESH_WORKER=0` and `PAIR_TRADING_COLLECTOR=0`, web on `100.112.66.11:3150` against it; owner opens `/pair-trading/timeline` and `/pair-trading/pair` (User Confirmation) and the report names the coins meeting REF 11.2 (3 coins) and 11.3.
12. After merge: CI green on the merge SHA; live API restart by Main with owner approval through `scripts/pc-sync/sync-main.ps1` only.

High-risk pack: not required (no schema, auth, billing, migration or collector change). Backlog: none. Known gaps: PVL7-6, PVL7-7. Accepted by: owner answers Q1-Q10 (2026-12-09) and UI decision (2026-12-10).

Gate: PASS

## EVL + Review (Phase 07, 10-12-26)

Independent EVL + review + UI polish on PR #279 (execute 2932a035..e27ba98f; fixes 2f618c12, 21f84ef3, 7d4bc058).

Gates (run once after the last edit):
- pytest `api/tests/pair_trading` + `api/tests/tooling_guards` + `test_daily_gap_e2e.py` (incl. seed tests, after e27ba98f): 1732 passed, 1 skipped.
- vitest 1037 passed / 105 files; tsc exit 0; `build:islands` + `next build` exit 0.
- E2E `COMPARISON_E2E=1` timeline, pair, screen, supply, headlines: 53 passed; timeline + pair re-run after the last UI edit: 16 passed.
- Forbidden-path diffs (gates 8, 9) empty; all changed files `i/lf`; no new dependency; no collector change. Full API suite: PR CI `api — pytest` pass.

Fixes (owner priority CR-P07-6):
- High: Dusk did not reach the swim lanes (stage sat on the light `--an-*` ground). Stages opt into `data-board-surface="comparison"`; Dusk verified dark in both views.
- Medium: label collisions/clipping. Mark labels placed right/left/hidden (hover, focus) with no overlap or edge clip; gap phrases placed only in free stretches; `today` label in its own footer.
- Medium: noise. Gap segments merged per contiguous stretch, each phrase drawn once per row, quieter bands; undrawn phrases stay in the DOM (assistive tech) and as band tooltips, never 0.
- Medium: conditions lane now one lane row, numbers on one line at their time (full text on hover), named states kept.
- Medium: a URL window outside the data span gave an inverted window; now clamped or falls back to the default (tests added).
- Screenshots: `web/e2e/artifacts/p07-{timeline,pair-evidence}-{paper,dusk}-v2.png` (not committed).

Review: D-P07-1/2 (third view in nav pins) consistent with P07-11; freshness guard line is the single allowed tripped line; the 4th count (`coins_schedule_source_unavailable`) keeps the partition exact; moved votes shown as first stored, never twice (CR-P07-3, no `prior` column: Info); announced-only = dashed outline; governance seed uses the fixture map. No verdict words or colours; one CoinGecko attribution (layout.tsx); single-click alternatives, roving tabindex, Escape, reduced motion present.

Mutation testing: clustering (26 px, no chaining), sweep-line packing, gap segmentation, merge, label placement, composer partition/counts, URL parsing. Survivors (out-of-range covered span, contained merge, label-on-label, schedule partition, legs outside the universe) killed by new tests.

EVL: PASS
