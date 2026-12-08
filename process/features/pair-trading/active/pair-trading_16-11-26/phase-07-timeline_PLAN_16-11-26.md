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

(placeholder — vc-validate-agent writes this section before EXECUTE)
