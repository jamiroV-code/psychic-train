---
name: plan:pair-trading-umbrella
description: "Pair Trading section - umbrella/orchestration plan for the 9-phase program (supervised, no autonomy)"
date: 16-11-26
metadata:
  node_type: memory
  type: plan
  feature: pair-trading
  phase: umbrella
---

# Pair Trading - Umbrella Plan

**Date**: 16-11-26
**Complexity**: COMPLEX
**Status**: 🧪 CLOSE-OUT 12-12-26 (Phases 01-08 ✅ VERIFIED: 01 17-11-26, 02 21-11-26, 03 27-11-26, 04 06-12-26, 05 09-12-26, 06 09-12-26, 07 10-12-26, 08 08-12-26; Phase 09 - Integrated proof evidence complete 12-12-26 (S9 R1-R9 PASS, AC-11 PASS), ✅ VERIFIED pending owner User Confirmation; see "Program Close-out")

- Program type: PHASE PROGRAM (9 phases, gated joins, supervised)
- Feature folder: `process/features/pair-trading/`
- Program folder: `process/features/pair-trading/active/pair-trading_16-11-26/`
- SPEC (frozen, canonical, not copied or moved): `process/general-plans/active/pair-trading_16-11-26/pair-trading_SPEC_16-11-26.md`
- Shared contracts: `pair-trading-contracts_REF_16-11-26.md`. File ownership: `phase-blast-radius-registry.md`.

**TL;DR:** Nine phases deliver the Pair Trading section the SPEC describes: universe and identity first, then bar collection, the screen chart, the pair workbench, headlines, unlock and supply evidence, the timeline, market conditions, and a final whole-section proof. This file fixes the order, the gates, the owner decisions and the safety rules. It approves nothing: each phase needs its own validation, the owner's explicit "ENTER EXECUTE MODE" and an independent check afterwards.

## Overview

The site today has a 30-coin screener and an 18-coin cointegration page at `/pairs`. The new section, at `/pair-trading`, covers every coin that passes the narrative top-100 filters (74 on the 11-11-26 snapshot), shows data only, and leaves `/pairs`, the screener and the narrative eligibility rules untouched. Context read for this plan: `process/context/all-context.md`, `architecture.md`, `operating-instructions.md`, `north-star.md`, `decisions.md`, `data-sources/all-data-sources.md`, `tests/all-tests.md`, `process/development-protocols/phase-programs.md`.

Date note: `date +%d-%m-%y` returned 16-11-26 on the day of writing, which matches the approved folder date, so no date mismatch exists. The program folder has the same name as the SPEC's folder under `general-plans/active/`; that was approved at kickoff and is deliberate.

Quick links: [Charter](#program-goal-charter) / [Goal block](#stable-program-goal-supervised-copy-paste-only-after-owner-approval) / [Phase Ordering](#phase-ordering) / [AC coverage](#acceptance-criteria-coverage) / [Owner decisions](#owner-decisions-and-prerequisites) / [Blockers](#open-blockers) / [Current state](#current-execution-state)

---

## Program Goal Charter

```
Pair Trading - Program Goal Charter

North star:
- One section where the trader compares every narrative-eligible coin from a shared starting
  point, picks a long and a short leg, and reads dated, sourced evidence for each leg, with no
  computed verdict and no invented or silently missing number.

Definition of done (all of these work on the owner's PC with real approved sources):
1. /pair-trading opens from the navigation; /pairs is unchanged in name, address and content.
2. The coin list equals the narrative eligible list for the same snapshot; every source value is
   attached by checked identity or reads "identity unverified".
3. Bars for 1m, 5m, 15m, 1h, 4h, 1d are collected inside an owner-approved venue share, gaps kept.
4. The workspace has exactly three views, Screen, Pair and Timeline, with a headline side lane;
   status, supply evidence and market conditions sit inside them. Together they meet AC-4 to AC-18.
   Every return, ratio, dollar result and unlock dollar measure is computed from US-dollar prices
   through a dated, sourced quote-to-USD conversion; no peg is assumed.
5. Any single source can fail or go stale and the section still opens with that area marked.
6. The no-verdict gate passes over all section data and wording (AC-19).

What "verified" means (program level):
- A phase is VERIFIED only when: its automated gates pass on the head commit; its Hybrid
  acceptance criteria have a recorded owner-PC probe; real data from approved sources flows for
  the criteria it owns (a blanket "unavailable" panel does not count); regression checks on
  earlier phases and on /pairs pass; an independent party re-ran the gates; the owner confirmed.
- validate-contract gates must be recorded alongside phase gates and regression evidence for a
  phase to reach VERIFIED. A phase without a validate-contract (or documented skip reason)
  cannot be marked VERIFIED.

Scope tiers -> phase mapping:
- Tier 1 foundation (section, universe, identity, honesty contract) -> Phase 01
- Tier 2 market data (budget, bars, screen, pair, conditions) -> Phases 02, 03, 04, 08
- Tier 3 evidence (headlines, unlocks and supply, timeline, leg evidence) -> Phases 05, 06, 07
- Tier 4 whole-section proof -> Phase 09
- This program retires Tiers 1-4.

Explicitly out of scope (deferred):
- Everything in the SPEC "Research candidates" table (computed picks, thresholds, timeframe
  suggestion, flush detection, wallet tracking, alerts, saved pairs, macro/options calendars).
- Any change to /pairs, the screener, the narrative eligibility rules or the perp trigger system.
- Paid data, bot-check bypass, orders, public access, full article text.

Hard safety constraints (non-negotiable, per phase):
- No provider call to a source without a recorded owner approval for that source.
- No write outside the phase's rows in phase-blast-radius-registry.md; never touch .github/,
  the perp lane's files or cache, /pairs, or unrelated modified files in the checkout.
- Never fabricate, zero-fill, interpolate or carry forward a value; never bridge a source gap.
- Never rewrite an archived daily snapshot; never commit archived third-party data.
- Never push to main; never merge or close a PR without the D-32 readiness conditions.
- Commit each phase's execution changes before starting the next phase.
  Keep process/plan/context commits separate from execution commits.
```

---

## Stable Program Goal (supervised; copy-paste only after owner approval)

```
SESSION GOAL: pair-trading - Pair Trading section (SUPERVISED)
Ref: process/features/pair-trading/active/pair-trading_16-11-26/pair-trading-umbrella_PLAN_16-11-26.md

TARGET: advance ONE phase at a time until all 9 phases are VERIFIED:
- all 20 SPEC acceptance criteria proven as mapped in the umbrella
- every phase exit gate and regression check green, owner-PC probes recorded
- Test tiers: automated (iterate-until-green) / hybrid (fix-if-in-blast-radius) / agent-probe (record-judgment, never sole proof)

AUTONOMY: NONE. No standing approval exists. Before any subagent spawn read:
1. Umbrella ## Current Execution State -> loop step + validate-contract status
2. Phase plan ## Phase Loop Progress -> first unchecked box

PER-PHASE LOOP (7-step inner loop R -> I -> P -> PVL -> E -> EVL -> UP, never skip, never reorder; SKIPS SPEC):
  1 RESEARCH -> 2 INNOVATE -> 3 PLAN-SUPPLEMENT -> 4 PVL -> 5 EXECUTE -> 6 EVL -> 7 UPDATE-PROCESS
- PVL NEVER skipped. Placeholder or partial validate-contract = blocked.
- STOP after PVL: show the owner the contract; EXECUTE starts only on the owner's explicit
  "ENTER EXECUTE MODE" naming that phase.
- EVL is run by a party other than the implementer.
- STOP after UPDATE-PROCESS: owner confirms before the next phase starts.
- Every subagent FIRST ACTION: vc-context-discovery AND vc-plan-discovery.
- Every phase-END: invoke vc-agent-strategy-compare for the next step.

HARD STOPS (pause, wait for owner):
- any source without a recorded approval; D-PT-2, D-PT-4, P-PT-INV or P-PT-FX not settled
- irreversible or outward-facing action (push, merge, deploy, scheduled-task registration)
- need to edit a file outside the phase's registry rows
- net gate BLOCKED; a supply family below its real-data minimum
- plan marks "pause required"; validate-contract is a placeholder

SAFETY (never override):
- no provider call without approval; no fabricated, filled or bridged value
- never touch .github/, /pairs, narrative eligibility, perp lane files or cache
- archived snapshots are immutable and never committed
- commit each phase before advancing; process and execution commits separate

TEST GATES (every phase exit; run once after the last edit):
  node .claude/skills/vc-generate-plan/scripts/validate-plan-artifact.mjs <phase-plan>
  node .claude/skills/vc-generate-phase-program/scripts/validate-phase-stub.mjs <phase-plan>
  node .claude/skills/vc-generate-phase-program/scripts/validate-umbrella-artifact.mjs <umbrella>
  node .claude/skills/vc-audit-plans/scripts/validate-umbrella-state.mjs <umbrella>
  node .claude/skills/vc-audit-plans/scripts/validate-phase-reports.mjs <umbrella>
  (<umbrella> = the Ref path above)
  plus the phase's RT tier: uv run --project api pytest api/ -q | pnpm --filter web test |
  pnpm --filter web exec tsc --noEmit | cd web && pnpm build:islands | cd web && pnpm test:e2e

VALIDATE CONTRACT: per phase, written by vc-validate-agent into the phase plan before EXECUTE. Status today: pending for all phases.

START: Phase 0 (outer plan validation) is current. Then Phase 01, loop step RESEARCH, only after the owner approves the plan set.
```

---

## Phase Ordering

| Phase | Plan file | Scope summary | ACs | Depends on |
|---|---|---|---|---|
| 0 (pre-program) | this file | Plan set written, validated once, approved by the owner | - | - |
| 01 - Identity | `process/features/pair-trading/active/pair-trading_16-11-26/phase-01-identity_PLAN_16-11-26.md` | Section route and nav entry, coin list with per-source identity states, status panel, universe parity, identity registry, source gate, value envelope, no-verdict gate, seeder runner | 1, 2, 3; opens 19, 20 | Phase 0 |
| 02 - Collection | `process/features/pair-trading/active/pair-trading_16-11-26/phase-02-collection_PLAN_16-11-26.md` | Venue budget, bar store and collector for six intervals, quote-to-USD conversion series, collection diagnostics in the status panel | enables 4-8, 13, 18; part of 20 | 01 |
| 03 - Screen | `process/features/pair-trading/active/pair-trading_16-11-26/phase-03-screen_PLAN_16-11-26.md` | Anchored percent-return chart and list, late start, gaps, narrative filter, counts | 4, 5 | 01, 02 |
| 04 - Pair | `process/features/pair-trading/active/pair-trading_16-11-26/phase-04-pair_PLAN_16-11-26.md` | Ratio with real-width gaps, three separate figures, per-venue activity, pair context | 6, 7, 8 | 01, 02, 03 |
| 05 - Headlines | `process/features/pair-trading/active/pair-trading_16-11-26/phase-05-headlines_PLAN_16-11-26.md` | Headline side lane: publisher and exchange-announcement lanes, rule tagging, dedupe, refresh, missing states, market-wide rows | 10, 11, 12 | 01 (exchange-host adapters: 02) |
| 06 - Supply | `process/features/pair-trading/active/pair-trading_16-11-26/phase-06-supply_PLAN_16-11-26.md` | Stage 1: daily as-published unlock archive. Stage 2: size measures, kinds, revisions, five supply families, shown in the coin drawer and later on Pair and Timeline | 13, 14, 15, 16 | Stage 1: 01. Stage 2: 02 |
| 07 - Timeline | `process/features/pair-trading/active/pair-trading_16-11-26/phase-07-timeline_PLAN_16-11-26.md` | Governance collector, Timeline view with agenda and coverage counts, per-leg evidence panel on Pair | 17, 9 | 04, 05, 06, 08 |
| 08 - Conditions | `process/features/pair-trading/active/pair-trading_16-11-26/phase-08-conditions_PLAN_16-11-26.md` | Market-condition numbers as a strip on Screen and Pair, no state name or suggestion | 18 | 02, 03, 04 |
| 09 - Integrated proof | `process/features/pair-trading/active/pair-trading_16-11-26/phase-09-integrated-proof_PLAN_16-11-26.md` | Each source failed in turn, staleness, full no-verdict gate, all owner-PC probes, `/pairs` unchanged | 19, 20 final; re-proves 3, 8, 11, 14, 16 | 01-08 |

Phase plans 02-09 were written by three plan workers (02/03/04/08, 05/06, 07/09) against the contracts REF; all nine phase drafts exist. Their open contract requests (CR-05-1, CR-06-1, CR-06-2) were resolved by the contract owner on 17-11-26 and propagated to the REF, the registry and the affected plans (Current Execution State).

### Join Conditions

- Phase 01 MUST NOT start until Phase 0 exit gate passes and the owner approves the plan set.
- Default order, one phase at a time: 01 -> 02 -> 03 -> 06 Stage 1 -> 04 -> 08 -> 05 -> 06 Stage 2 -> 07 -> 09 (owner decision 2026-11-21: Phase 03 before Phase 06 Stage 1, so the first visible screen is built from the prices Phase 02 already collects; earlier order 02 -> 06 Stage 1 -> 03 from 18-11-26, registry R-4 20-11-26). The owner may start 05 or 06 Stage 2 any time after 02.
- Phase 06 Stage 1 (the daily archive) starts after Phase 03 (owner decision 2026-11-21; until then it was "as soon as Phase 02 is VERIFIED"), on a branch from Phase 03's head (its CoinGecko steps need Phase 02's ledger, VERIFIED 2026-11-21), once Stage 1 passes PVL and curation batch B01 is approved by the owner entry by entry (unlock source chosen 18-11-26: curated schedule files `curated-unlock-schedules`, with `unlock-page-watch` and `xrpl-escrow`), because that history cannot be recovered later. It touches no shared entry file except its own `sources.json` rows, its own lines in the shared sources-gate assertion, and its own row-1 and row-4 lines in `collector_jobs.py` and in the shared job-list assertion (registry R-4).
- Phase 02 MUST NOT start until Phase 01 is VERIFIED. Phase 03 follows 02; Phase 04 follows 03; Phase 08 follows 04.
- Phase 05's exchange-host adapters and all of Phase 06 Stage 2 MUST NOT start until Phase 02 is VERIFIED (venue budget and US-dollar conversion).
- Phase 07 MUST NOT start until Phases 04, 05, 06 and 08 are VERIFIED. Phase 09 MUST NOT start until Phases 01-08 are VERIFIED.
- Changes against the approved kickoff graph, flagged for the owner: with three views and explicit registration, phases that add to the same page run in sequence (03 -> 04 -> 08 -> 07 on the Screen and Pair pages); Phase 06's dollar measures and the exchange-host adapters of 05 and 06 wait for Phase 02. Shared entry files have one holder at a time; the transfer order is in the registry.

---

## Per-Phase Entry / Exit Gates

| Phase | Entry | Exit gate (what green proves) |
|---|---|---|
| 0 | Program start | All ten plan files exist; three validators run once with no blocking failure; owner approves. Proves the plan set is coherent, nothing more. |
| 01 | Phase 0 done | Coin list equals the narrative eligible list coin for coin; identity fixture cases pass; live identity matrix recorded on the owner's PC and the registry content reviewed by the owner; nav and `/pairs` E2E pass. Proves AC-1, AC-2, AC-3. |
| 02 | 01 VERIFIED; D-PT-2 and D-PT-4 answered; P-PT-INV written; bar sources approved; P-PT-FX conversion source validated and approved for every non-USD quote in use | A full sweep stays inside the approved share (fake-clock test and owner-PC probe); bars and conversion bars round-trip the store; US-dollar values match hand-computed values with a moving rate; a missing conversion bar reads "conversion unavailable"; gaps reported, not filled. Proves collection and conversion, not any chart. |
| 03 | 02 VERIFIED | Golden values for every anchor type and both modes; late-start, gap, unavailable and anchor-not-covered states seeded and shown. Proves AC-4, AC-5. |
| 04 | 02, 03 VERIFIED; activity sources approved | Ratio, three figures and gap geometry match hand-computed values; per-venue activity never summed; real shapes pinned on the owner's PC. Proves AC-6, AC-7, AC-8. |
| 05 | 01 VERIFIED; at least one publisher and one announcement source approved | Tagging, dedupe, refresh and missing-state scenarios pass; labelled-sample accuracy recorded and labels confirmed by the owner. Proves AC-10, AC-11, AC-12. |
| 06 | Stage 1: 01 VERIFIED; `curated-unlock-schedules` approved (18-11-26) and batch B01 approved entry by entry; XRPL server approved after S1-0.7 before the escrow check; Demo key set. Stage 2: 02 VERIFIED, supply sources approved, curation complete or each remaining coin decided by the owner | Archive running daily on the owner's PC (batch B01 in two consecutive daily snapshots); four measures (dollar ones through the conversion rule), kinds and revisions match hand-computed values; each supply family at its real-data minimum or BLOCKED and with the owner. Proves AC-13 to AC-16. |
| 07 | 04, 05, 06, 08 VERIFIED; governance source approved | Timeline and agenda show the same events with three coverage counts; real governance periods and market-wide rows flow; evidence panel states a reason per empty category; the workspace has exactly three views. Proves AC-17, AC-9. |
| 08 | 02, 03, 04 VERIFIED | Golden values for each number; wording gate passes; strip shown on Screen and Pair. Proves AC-18. |
| 09 | 01-08 VERIFIED | Each source failed in turn on the seeded stack; stale case; full payload wording gate; every owner-PC probe recorded; `/pairs` E2E unchanged. Proves AC-19, AC-20 for the whole section. |

---

## Per-Phase Loop

Each phase runs the 7-step inner loop `R -> I -> P -> PVL -> E -> EVL -> UP` from `process/development-protocols/phase-programs.md` (SPEC is skipped; it ran once).

1. **RESEARCH** - re-read the phase plan, the contracts REF, upstream reports and current source; record drift.
2. **INNOVATE** - decide the approach; Decision Summary with rejected alternatives.
3. **PLAN-SUPPLEMENT** - write gaps into the phase plan, or mark "n/a - research clean".
4. **PVL** - vc-validate-agent writes the validate-contract in the phase plan.
5. **EXECUTE** - only after the owner's explicit "ENTER EXECUTE MODE" for that phase.
6. **EVL** - an independent tester re-runs the gates and the regression checks.
7. **UPDATE PROCESS** - phase report, this file's Current Execution State, commit.

**PVL is NEVER skipped.** A placeholder `## Validate Contract` = blocked.

---

## Supervised Execution Rules (this program has no autonomous mode)

The template's "Autonomous Execution Rules" section is replaced. No `/goal` consent has been given.

- The owner approves at three points in every phase: after PVL (before EXECUTE), at each owner decision or source approval, and after UPDATE PROCESS (before the next phase).
- A CONDITIONAL or BLOCKED net gate goes to the owner. Nothing proceeds "autonomously with gaps on record".
- Backlog is not a way to pass an acceptance criterion. A criterion that cannot be proven keeps its phase BLOCKED.
- Plan workers and execute workers do not spawn subagents unless a phase plan's recorded strategy and the owner allow it.
- An autonomous variant would be a separate, explicit owner opt-in later; it is not drafted here.

Plan-creation strategy (vc-agent-strategy-compare, recorded at kickoff, score 6/7): contracts-first, one contract owner then three plan workers in one batch; agent-team mechanism unavailable in this harness, so coordination is through this file set and messages to the contract owner. Each phase plan records its own strategy result.

---

## Acceptance Criteria Coverage

| AC | Phase | Strategy | Note |
|---|---|---|---|
| AC-1 | 01 | Fully-Automated | nav scenario plus `web/e2e/pairs.spec.ts` unchanged |
| AC-2 | 01 | Fully-Automated | parity against `discovery.eligibility` on the same snapshot |
| AC-3 | 01 (re-proved 09) | Hybrid | owner-PC identity matrix |
| AC-4, AC-5 | 03 | Fully-Automated | late listing distinct from missing history (REF 8.4); co-movement with BTC (owner decision 2026-11-20, REF 17) is Screen context beside them, not a SPEC criterion, held to AC-19 and AC-20 |
| AC-6, AC-7 | 04 | Fully-Automated | formulas frozen in REF 8.5 |
| AC-8 | 04 (re-proved 09) | Hybrid | per-venue shapes pinned on the owner's PC |
| AC-9 | 07 | Fully-Automated | |
| AC-10, AC-12 | 05 | Fully-Automated | |
| AC-11 | 05 (re-proved 09) | Hybrid | owner confirms labels once |
| AC-13, AC-15 | 06 | Fully-Automated | |
| AC-14, AC-16 | 06 (re-proved 09) | Hybrid | real minimums per family (REF 12.4) |
| AC-17 | 07 | Fully-Automated plus real-source minimums | governance and market-wide sources assigned (REF 11.2, 11.3) |
| AC-18 | 08 | Fully-Automated | |
| AC-19 | opened 01, extended by every phase, final 09 | Fully-Automated | source text exempt from word checks, computed and third-party fields are not (REF 13) |
| AC-20 | envelope 01, own sources in each phase, final 09 | Fully-Automated | |

All 20 criteria have an owning phase. Agent-Probe is never the sole proof.

---

## Owner Decisions and Prerequisites

Each is asked at the phase that needs it; the plan worker for that phase states the options and a recommendation. Answered so far: Identity review (G6, 17-11-26); D-PT-PERP (deferred 17-11-26, then "go ahead" with the rule 17-11-26); on 17-11-26 D-PT-2, D-PT-4, P-PT-INV, P-PT-FX, the Phase 02 source approvals, and the Phase 06 supply input, `retain_raw` and run time; on 18-11-26 the Phase 06 unlock-schedule source (curated schedule files, page watcher, on-chain checks with XRP first; B-11 resolved), the XRPL server (`xrplcluster.com` approved, `s2.ripple.com` fallback only) and XRP in batch B01; on 19-11-26 the identity probe v2 differences (all but six USD-quoted spot keys) and the Demo key (set as a Windows user variable). Open: the curation batch reviews (B01 before the first real snapshot).

| ID | Needed before | Question | Answer or recommendation |
|---|---|---|---|
| D-PT-2 | Phase 02 EXECUTE | Collector inside the API or as a separate process (a new always-on process on your PC)? | ANSWERED 2026-11-17: B, a separate process with its own Windows logon task (REF 9). `api/main.py` is not edited by Phase 02 |
| D-PT-4 | Phase 02 EXECUTE | Retention above the north-star "about 200 bars" note | ANSWERED 2026-11-17: A. 1m 31 days, 15m 90 days, 1h 2 years, 1d all; 5m and 4h are derived (REF 8.2). The entry in `process/context/decisions.md` is still owed by the Master Planner |
| P-PT-FX | Phase 02 EXECUTE | A validated, approved quote-to-USD conversion source for every non-USD quote the bar sources use (REF 8.6) | ANSWERED 2026-11-17: Bitstamp `usdtusd` and `usdcusd`, after a one-time probe that keeps no data and measures 1m trade coverage. A quote under 90% uses Kraken; no peg. A Kraken share is asked only if the fallback triggers |
| Later venue-host shares | Phase 05 Step I; Phase 06 Stage 2 borrow; Phase 04 none (owner 2026-11-29); perp bar hosts | Your approval of a share for each venue host a later phase newly calls, from that phase's caller inventory (REF 9, `budget_shares.json`) | Asked at that phase's research. Proposed for the perp bar sources: `fapi.binance.com` 480 weight/min, `api.hyperliquid.xyz` 240 weight/min; not approved |
| Supply-input source | Phase 06 Stage 1 (snapshot), Stage 2 (live measures) | Which source gives circulating and maximum supply (REF 12.1) | ANSWERED 2026-11-17: CoinGecko `/coins/markets` (row `coingecko-supply`) with a free Demo key. The owner creates the key and sets it in the private env as `PAIR_TRADING_COINGECKO_DEMO_KEY` (REF 14). Collect and retain; `retain_raw` = no; display asked at Stage 2 |
| CoinGecko free plan | Phases 02, 06, 04, 08 (each at its CoinGecko step) | Which CoinGecko Demo-plan data the section collects, keeps and shows, inside which call budget | ANSWERED 2026-11-19: nine rows (REF 16): markets hourly, tickers with depth twice daily, derivatives every 4 h, coin profile weekly, 365-day daily chart backfill then monthly (shown only as "CoinGecko aggregate" for coins with no verified market, never a bar source), global hourly, categories daily, public treasury weekly, identity probe weekly; ~7,400 calls/month under a hard cap of 9,500 per UTC month and 50 per 60 s for `api.coingecko.com` (Phase 02 ledger); collect, retain, display; "Powered by CoinGecko" on every section page. Excluded: trust score, insights, fear and greed, paid-only endpoints. OPEN: whether terms 6.1 (refresh within 24 h) applies to the weekly and monthly rows 4, 5, 8 and 9, asked by the owning phase at RESEARCH if it does |
| Phase 06 run time | Phase 06 Stage 1 | Local time of the daily archive task | ANSWERED 2026-11-17: 12:00 local, with catch-up after a missed start |
| Phase 06 unlock-schedule source | Phase 06 Stage 1 schedule archive | Which source gives the unlock schedules | ANSWERED 2026-11-18: a curated schedule file built from each project's own tokenomics documents, one primary-source link per event, owner review in batches with approval recorded per entry, snapshotted daily so every change is dated. DefiLlama rejected (2026-11-17); Mobula not pursued. Batch order: the 37 coins with lead links, then continuous-emission rows for rule-based issuers, then the rest (Phase 06 plan, design decision 17) |
| Phase 06 page watcher | Phase 06 Stage 1 | Record once a day whether each cited project page changed | ANSWERED 2026-11-18: yes; status, `ETag`/`Last-Modified` and a hash only, no page copy; robots and bot checks respected. Hosts = the project domains cited by approved entries, approved with each batch |
| Phase 06 on-chain checks | Phase 06 Stage 1 | Check schedules on chain where they are provable | ANSWERED 2026-11-18: yes, XRP escrow first, as an evidence check, not a replacement. ANSWERED 2026-11-18 after Phase 06 Step S1-0.7: XRPL server `xrplcluster.com` approved (`s2.ripple.com` fallback only); XRP joins curation batch B01 |
| Phase 06 revision dating (AC-15) | Phase 06 Stage 1 | Is "changed on the date we found it" acceptable for the revision history | ANSWERED 2026-11-18: accepted |
| Phase 06 curation batches | Phase 06 Stage 1 (batch 1 before the first real snapshot), then each batch | Owner review of each batch, per coin: approve, or change with a reason | OPEN, recurring: B01 approved 2026-11-27 (dogecoin, tron, whitebit, ripple; BNB directly), B01b approved 2026-11-28 (bitcoin, chainlink, solana, near, ethereum, hyperliquid; 11 entries effective); B02-B08 next (S1-G3), with the hand re-check of `whitebit.com/wbt` (O-P06-WBT-MANUAL). The CoinGecko Demo key is set (Windows user variable, 2026-11-19; presence checked by Main) |
| Identity review | Phase 01 exit | Your one-time review of the identity registry content after the live probe | ANSWERED 2026-11-17: "approve as proposed" (122 verified / 308 unverified / 0 legacy, `status: reviewed`, commit `c3792419`). Probe v2 differences: ANSWERED 2026-11-19 (Phase 02 Step 0.10f): every difference approved except the six USD-quoted spot keys, which stay unverified |
| Below-minimum supply family | Phase 06, only if it happens | What to do with a family that cannot reach its real-data minimum | Stays BLOCKED until you decide |
| D-PT-5 | only if you want it | Shared Hyperliquid snapshot collection with the perp lane | No agreement exists; default is separate copies within the approved share |
| P-PT-INV | Phase 02 EXECUTE | Written inventory of every caller of each exchange host from the owner's PC and other machines | ANSWERED 2026-11-17: "Only the deployed site API, the attention collector and the perps collector on this PC. No VPN or exit node." Approved shares: Binance spot 1,200 of 6,000 weight/min; Bybit 50 of 600 requests per 5 s; Bitstamp 600 of 10,000 requests per 10 min (REF 9) |
| Source approvals | each phase | One approval per source through the existing workflow | Approved 2026-11-17 (collect, retain, display): `binance-spot`, `bybit-spot`, the conversion source (Bitstamp, or Kraken for a quote the probe sends there). `coingecko-supply` collect and retain. Rejected: `defillama-emissions`. Perp bar sources wait for verified perp markets. Table in REF 6 |
| D-PT-PERP | Phase 02 entry (before any perp data in Phase 02/04) | Rule for verifying perp-market identity | ANSWERED 2026-11-17: go ahead (REF 5 rules 9-10). A perp is verified when the venue's own index-constituent list names an already verified spot market of the coin, with the multiplier from the venue. Hyperliquid passes only as a second venue, through `price-consistency`. The probe fix (per-exchange CoinGecko tickers, Hyperliquid quote, missing coin) is approved and runs before Phase 02 builds (REF 5 rules 11-12) |
| Co-movement with BTC (CR-CM-1) | Phase 03 and Phase 04 PVL | Build the co-movement-with-BTC display researched 19-20 Nov, and where | ANSWERED 2026-11-20: build it; Screen part (chart tab, list columns, drawer block) in Phase 03, Pair-view part (legs' beta and residual volatility, the pair's trailing 30-day spread volatility, BTC exposure at the chosen split) in Phase 04. Defaults: 1h returns over 30 days (720 bars); 7d and 90d as context with BTC's own 7d and 90d volatility beside them; a value needs at least 80% of the window's bars, else "not enough history" (replaces the 60-bar minimum); no daily-return correlation under 30 days. Not shown: badges or alerts, colour by value, pair scores, direction arrows. REF 17. An addition beyond the frozen SPEC's wording, recorded here as an owner decision; the SPEC is not edited |
| O-CG-STORE (Q-CG-1) | Phase 06 Stage 1 first live CoinGecko job (S1-H3); phases 04, 08, 06 Stage 2 at their CoinGecko steps | CoinGecko terms 6.1.1 ("refresh the cache at least every 24 hours"): how stored CoinGecko data is refreshed and kept | ANSWERED 2026-11-20, option "pragmatic": every current value (price, supply, market value, profiles, tickers, derivatives, global and category figures, treasury holdings, latest aggregate price) refreshes at least daily and reads `stale` ("CoinGecko value older than 24 h") past 24 h; dated daily records (the supply archive member, row 5's 365-day history) are kept as history, each stamped with its date and "via CoinGecko"; profiles keep only the newest copy per coin; row-1 hourly snapshots deleted after 48 h. Cadences: row 4 weekly -> daily, row 2 twice daily -> daily, row 8 weekly -> daily, row 5 adds a daily latest price for no-market coins. Budget 8,150 calls/month before row-2 paging (cap 9,500; ~1,350 left); row-2 paging unmeasured, Phase 04 stops and asks if it does not fit (REF 16.2, CR-CG-2) |
| O-CG-ENC (Q-CG-2) | same as O-CG-STORE | CoinGecko terms 6.1.2 ("strong encryption ... should be applied to stored Data") on a Windows 10 Home PC without BitLocker or EFS | ANSWERED 2026-11-20, option "dpapi": stored CoinGecko response values are encrypted at rest with Windows DPAPI (`CryptProtectData`, per-user scope) in `coingecko_store.py` (Phase 06 Stage 1 S1-CG1), used by every later CoinGecko row; readers decrypt; a file that fails to decrypt reads `source-unavailable` ("stored CoinGecko file unreadable"), never 0 (REF 16.3, 16.4, CR-CG-3). The identity probe's proposal and report hold no CoinGecko response values (checked 20-11-26) |
| O-19 (Phase 02 identity-probe shares) | Phase 02 weekly identity probe job | Shares on `fapi.binance.com` and `api.hyperliquid.xyz` for the probe's identity verification reads (perp rules 9 and 10) | ANSWERED 2026-11-21: `fapi.binance.com` 240 of 2,400 weight per 60 s, `api.hyperliquid.xyz` 120 of 1,200 weight per 60 s, for the Phase 02 weekly identity probe's verification calls only; no `collect`, `retain` or `display` change, no perp bar collection approved. The probe's `api.binance.com` and `api.bybit.com` calls also go through the ledger on those hosts' existing shares. Phase 02 adds the two `budget_shares.json` rows (REF 9, REF 15 CR-PT-02-5) |
| O-NEXT-03 (phase order after 02) | Phase 02 close | Which phase follows Phase 02 | ANSWERED 2026-11-21: Phase 03 - Screen, not Phase 06 Stage 1. Reason: the first visible screen is built from the prices Phase 02 already collects. Phase 03 starts with a mockup of the Screen and Pair views for the owner, then its RESEARCH / PLAN-SUPPLEMENT / PVL loop. Phase 06 Stage 1 (Validate Contract CONDITIONAL on C1/C3) runs after Phase 03 from Phase 03's head; C3 is closed by Phase 02 VERIFIED, C1 then needs Phase 03's exit numbers or a fresh baseline |
| O-MOCKUP-03 (Screen and Pair mockup) | Phase 03 PLAN-SUPPLEMENT and PVL | Do the drawn Screen and Pair views (`references/screen-view-mockup_21-11-26.png`, `references/pair-view-mockup_21-11-26.png`) show what you want? | ANSWERED 2026-11-21: "yes, this is what I want" for the Screen and Pair views as drawn; outliers on the returns chart are clipped at the axis edge with edge labels (every clipped line listed with its peak and latest value). This approval answers Phase 03 Q-P03-3 = A (mockup columns in the coin list; 90-day sparkline and change vs 90d in the coin drawer) and Q-P03-4 = A (BTC row "reference (1.00)" from a real `is_btc_reference` flag). Q-P03-1 = A (`read_usd_bars_many` by registry transfer) and Q-P03-2 = A (wording lines transfer to Phase 03) were decided by Main as contract coordinator. Applied as R-P03-1 to R-P03-7 (REF 8.3, 10, 15, 17.3, 17.4; registry). The Pair mockup's exchange-table layout was later changed by the owner (O-P04-TABLE, 2026-11-29) |
| O-WORDING-03 (budget-table wording) | Phase 03 Step W | Wording of the `/collection` budget cell for a host without a monthly cap | ANSWERED 2026-11-21: "no monthly allowance" becomes "no monthly limit (per-minute limit only)"; one line in `CollectionStatus.tsx` and one in its test, transferred from Phase 02 to Phase 03 (registry R-P03-2). Refined 2026-11-22 (owner answer to Q-P03-5 = B): "no monthly limit (per-minute limit only)" on hosts with a 60 s window; "no monthly limit (only the per-<window> s limit)" on other windows (for example Bybit 5 s, Bitstamp 600 s), the window read from `budget_shares.json` |
| O-UI-26 (new UI adoption) | Phase 03 EVL and owner preview | Adopt the new "justowling" Paper/Dusk UI for Pair Trading now, or wait until the perps branch reaches main | ANSWERED 2026-11-26: adopt it now by merging the perps branch `claude/perp-rfc002-s2` (at `63169177`) into `claude/pair-trading-p03-screen` (merge `e7dd98ed`; conflicts in `api/main.py`, `AppNav.tsx`, `islands/entry.js`, `playwright.config.ts` resolved keeping both sides) and restyling Pair Trading (`0eb4528c`). The owner previews Phase 03 only in the new UI. Consequences: Pair Trading can reach main only with or after `claude/perp-rfc002-s2`; the perps branch holds the shared files Pair Trading adds lines to (registry); new test baseline of the merged world (Current Execution State) |
| O-P06-S1-CONFIRM (Phase 06 Stage 1 confirmation) | Phase 06 Stage 1 acceptance | Does Stage 1 work as you want it? | ANSWERED 2026-11-28: confirmed by the owner, contingent on the cited-page watcher fix (O-P06-WATCH-TEXT) passing its review |
| O-P06-B01B (B01b two-day test) | Phase 06 Stage 1 acceptance | Does batch B01b need its own two consecutive daily snapshots before Stage 1 is accepted? | ANSWERED 2026-11-28: no extra two-day test for B01b |
| O-P06-XRP-ONCHAIN (XRP escrow dates) | Phase 06 curation of XRP | May the monthly XRP escrow dates seen on chain become schedule events in the curated XRP entry? | ANSWERED 2026-11-28: no; they stay on-chain evidence only (`xrpl-escrow`, REF 12.1). A current Ripple statement is researched in a later curation batch and reviewed by the owner (backlog B-k) |
| O-P06-QUOTE (stat-card quotes) | Phase 06 curation batches | How is a figure quoted when the page shows it only as a value with its label (a stat card)? | ANSWERED 2026-11-28: the quote is the value and its label joined by one space in display order, nothing added; the owner checks it in `show`; the ETH entry is unchanged (REF 12.5, REF 15 CR-P06-QUOTE) |
| O-P06-WATCH-TEXT (watcher fingerprint) | Phase 06 Stage 1 acceptance | Pages that look different on every visit raised a "changed" item daily: how should the watcher compare pages? | ANSWERED 2026-11-28: by a visible-text fingerprint (HTML parsed, script/style/noscript/template contents and comments dropped, text nodes kept, whitespace collapsed, SHA-256 of the UTF-8 text; other text types whitespace-collapsed; non-text raw bytes; body and text never written or logged), each record with `hash_kind`; a `hash_kind` change makes the next check a baseline with no review item (REF 12.1, REF 15 CR-P06-WATCH-TEXT) |
| O-BL-OWNER (status reason on the panel, B-l) | Phase 06 Stage 2 PLAN and PVL | Which phase shows a source's status reason on the status panel? | DECIDED 2026-11-28 by Main as contract coordinator: Phase 06 Stage 2. Its plan includes the contract-owner change (`reason` on `SourceStatus`, REF 4, `common.py` / `common.ts`) and the registry transfers for the reason lines in `SectionStatus.tsx` and `CollectionStatus.tsx`, listed as pending in the registry and granted at Stage 2 PVL (backlog B-l) |
| O-P06-WBT-MANUAL (WhiteBIT watcher page) | Phase 06 Stage 1 watcher, S1-G3 curation batches | `whitebit.com/wbt` shows a live WBT price in its visible text, so it would raise a "changed" item most days: what should the watcher do with it? | ANSWERED 2026-11-28: "Mark whitebit.com/wbt as 'not watchable' (no daily items); the next curation batch re-checks it by hand". Built as the `manual_recheck` list on the `unlock-page-watch` row (outcome `manual-recheck`, no request, no item; delisting gives a baseline), `f430a3d9`, review fix `31fbc4aa`; REF 12.1 CR-P06-MANUAL-RECHECK (`1c4d25df`, `bdf96531`) |
| O-NEXT-P06S1 (phase after Phase 06 Stage 1) | Phase 06 Stage 1 close | Phase 04 - Pair view or Phase 06 Stage 2 next? | ANSWERED 2026-11-28: Phase 04 - Pair view |
| O-P04-ACTIVITY (Q-P04-1 = A) | Phase 04 Step C | Where does the Pair view's per-exchange activity come from? | ANSWERED 2026-11-29 (owner): activity from own exchange bars and CoinGecko rows 2 and 3 only; no new data collectors, no new exchange limits; venue activity sources stay pending (REF 6, R-P04-6) |
| O-P04-TABLE (Q-P04-2 = A) | Phase 04 Steps C and E | How are own figures and CoinGecko figures laid out in the exchange table? | ANSWERED 2026-11-29 (owner): each exchange row shows own price and volume; directly underneath a separate "via CoinGecko" row with spread and ±2% depth (dated); futures rows with funding and open interest; nothing merged; an owner-approved change to the Pair mockup's table layout (REF 10 `/pair/activity`, 16.1 row 2) |
| CR-P04-3 / CR-P04-4 (Q-P04-3 = A, Q-P04-4 = C) | Phase 04 Steps C2a and B1a | Batched market reads and per-leg co-movement rows for the Pair view | DECIDED 2026-11-29 by Main as contract coordinator: add-only bar_store.read_usd_markets_many and co_movement.leg_rows by transfer (REF 8.3, 17.1, REF 15; registry) |

Observation (owner, 2026-11-17): EURC (euro stablecoin) passes narrative eligibility. Pair Trading keeps mirroring the narrative list; the question belongs to the narrative section owner (backlog `eurc-narrative-eligibility_NOTE_17-11-26.md`).

Research candidates added after the frozen SPEC (not features; the SPEC's own table is not edited):

| ID | Candidate | When | Record |
|---|---|---|---|
| RC-CM-1 | Re-run the pre-registered direction test of `research-btc-correlation.md` (decorrelation follow and fade, residual momentum and reversal; cost- and funding-adjusted, out of sample) on the site's own bars | once six months of Phase 02 1h bars exist for the eligible list (owner 2026-11-20) | REF 17.5; backlog `btc-comovement-direction-retest_NOTE_20-11-26.md` (B-g). No direction is shown or implied until then |

Not owner questions (technical defaults chosen from evidence at the phase's research and written into its plan): the order of bar sources per coin, the identity verification rule, the supply minimum numbers, and market-wide events coming from exchange-announcement rows. Read-only research on a candidate source (documentation and terms) proceeds at each phase's research step without waiting for approval; calling, keeping or showing its data does not.

## Open Blockers

| ID | Blocker | Affects | Safest next action |
|---|---|---|---|
| B-1 | Most sources are not approved yet. Approved: the Phase 01 probe hosts; on 17-11-26 `binance-spot`, `bybit-spot`, the conversion source and `coingecko-supply` | every phase's real-data exit | Owner approves sources one at a time at each phase entry |
| B-2 | No agreement with the perp lane on shared collection or on its planned word guard's scan scope. Its S1 code is in this checkout (REF 1, corrected 17-11-26) and is read-only for this program | 02, 04, 05 | Plans assume no integration; Phase 02 and 05 research re-read the perp plan read-only and report |
| B-3 | RESOLVED 17-11-26. Venue callers outside this checkout were unknown; the owner answered: only the deployed API, the attention collector and the perp collector, no VPN or exit node | 02 budget share | Shares approved (REF 9) |
| B-4 | "Large transfers to or from labelled wallets": research unresolved. Earlier research did not identify a free structured source; that is not proof none exists | 06, AC-16 | Phase 06 research continues the search and reads terms; without an approved source the family is BLOCKED and goes to the owner |
| B-5 | "Buyback or burn amounts with method text": research unresolved, same status | 06, AC-16 | Same as B-4 |
| B-10 | Conversion source chosen 17-11-26 (Bitstamp); its 1m trade coverage is not measured yet. If a quote falls under 90%, Kraken serves that quote, and `api.kraken.com` has no approved share | 02, then 03, 04, 06, 08 | Phase 02 Step D0 fill probe; a fallback asks the owner for a Kraken share before its first call. Until then, those figures read "conversion unavailable" |
| B-11 | RESOLVED 18-11-26. No unlock-schedule source after the owner rejected DefiLlama's undocumented emissions file (17-11-26); the owner chose the curated schedule file with a daily snapshot, a cited-page watcher and on-chain checks (XRP escrow first) | Phase 06 Stage 1 schedule archive (AC-13 to AC-15), then 07 | Phase 06 plan, REF 6 and 12 and the registry renamed to the curated source 18-11-26. Stage 1 now waits on PVL, curation batch 1 and the XRPL server approval, not on a source pick |
| B-6 | Contract-level venue identity is unverified for every coin; thousand-unit factors were read from symbol names only | 01, AC-3 | Phase 01 probe reads venue contract fields; unresolved coins stay "identity unverified" |
| B-7 | Hyperliquid publishes no listing date and its daily history may have a floor near 2020-08-19 | 03, AC-5 | Listing start stays "unknown" unless an announcement is recorded; such coins read "anchor not covered", never "late listing" |
| B-8 | Chain staking endpoints and Snapshot space ownership were not verified in this planning pass | 06, 07 | Named as candidates only; verified at those phases' research with approval |
| B-9 | The checkout has 31 unrelated modified files and an untracked SPEC folder; other lanes are active | all | Each phase works on its own branch from an agreed base and touches only its registry rows |

---

## Global Constraints

- SPEC constraints C-1 to C-20 apply to every phase; D-2 (data, not verdicts), D-16 (no bot-check bypass), D-26 (full RIPER for new slices), D-32 (merge readiness) from `process/context/decisions.md`.
- Never lower or edit an existing guard test; never widen a source's approval scope without the owner.
- Python computes every number; the web app formats only.
- No new dependency in `api/pyproject.toml` or `web/package.json` without a stop-and-ask.
- Live-provider checks are owner-PC steps; CI does not run Playwright, so E2E gates are run by workers and the independent tester.
- Commit each phase's execution changes before starting the next phase. Keep process/plan/context commits separate from execution commits.

### Freshness and platform rules for Phases 05-09 (RFC-004/RFC-005; added 07-12-26)

Base: `main` (freshness PR #254 merged; RFC-000..005 live). Every Phase 05-09 plan supplement maps its work to these rules; PVL checks them; a phase plan may not weaken one.

- F-1 Registry: every new page, router, chart or panel maps to a registered `DatasetSpec` in `api/data/dataset_registry.py` with `display_name`, `report_group`, `serves_sections`; collector-driven data uses `recovery_mode="observe_only"`, `retryable_manually=False`.
- F-2 Health: new responses carry `chart_health: ChartHealth | None = None`, vetted against `no_verdict.py`. New pages inherit `<FreshnessStrip domain="pair_trading" />` from `web/app/pair-trading/layout.tsx`; new chart containers mount `<ChartStatus />` and subscribe to `dataVersion`. Guards: `test_freshness_coverage_guards.py`, `freshness-coverage-guard.test.ts`.
- F-3 Storage: `cache.cache_root()` only (never bare `cache.CACHE_ROOT`); atomic writes via `cache._atomic_to_parquet` / `_atomic_write_json` / `_atomic_write_bytes` / `_replace_atomic` (never raw `os.replace(` or `.to_parquet(`); `supply_archive` keeps `os.link` first-write-wins; `bar_store` keeps its own per-call DuckDB connection (never `cache._connect()`).
- F-4 Telemetry: keep schemas and paths of `_collector/heartbeat.json`, `_status/<source>.json`, `_budget/<host>.json`, `supply/archive/<source>/<date>/`; every reason maps to `PAIR_TRADING_CLOSED_CODES` (`sanitize_pair_trading_reason`). The supervisor only observes Pair Trading; manual retry returns 409. No direct `api.telegram.org` calls.
- F-5 Runtime: one collector per cache root; API, collector and archive under the same Windows user (DPAPI); restart the collector after `collector_jobs.py` changes (R-4 append form in `test_collector.py`); every CoinGecko call through `budget.acquire/report`; the Demo key is scrubbed from `start-api.ps1`/`start-web.ps1` and resolved only by the two Pair tasks.
- F-6 Data root: the live cache root is now `<DataRoot>\cache` = `C:\Users\jamir\AppData\Local\my_site\data\cache` (`SCREENER_DATA_ROOT`), with live Pair data under `<DataRoot>\cache\pair_trading`; no longer `api\data\cache` in the checkout. Launchers resolve `-CacheRoot`, else config `CacheRoot`, else config `<DataRoot>\cache`, else `SCREENER_CACHE_ROOT`/`SCREENER_DATA_ROOT\cache`. `mysite-pair-archive` stays out of `deploy/register-tasks.ps1` (`register-archive-task.ps1`).
- F-7 Web: Paper/Dusk tokens only (`chart-ink.ts`, `pair-trading.css`, guard tests); exactly one `<CoinGeckoAttribution />`; REF 13 word lists; LF line endings; perps-held shared files get only Pair Trading's own lines. Pair Trading E2E specs stay off the frozen `offline-fixture.ts` clock (P17).
- F-8 Owner rules: Opus only (never Fable; on 429 wait); free tiers only; data, not verdicts; low usage (one agent at a time, targeted tests per step, full gates once, combined EVL + review); decisions via short forms with a recommended option.

---

## Durable Report Destinations

| Phase | Report path (inside this folder) |
|---|---|
| 0 | `process/features/pair-trading/active/pair-trading_16-11-26/phase-00-plan-set_REPORT_16-11-26.md` |
| 01 | `.../phase-01-identity_REPORT_16-11-26.md` |
| 02 | `.../phase-02-collection_REPORT_16-11-26.md` |
| 03 | `.../phase-03-screen_REPORT_16-11-26.md` |
| 04 | `.../phase-04-pair_REPORT_16-11-26.md` |
| 05 | `.../phase-05-headlines_REPORT_16-11-26.md` |
| 06 | `.../phase-06-supply_REPORT_16-11-26.md` |
| 07 | `.../phase-07-timeline_REPORT_16-11-26.md` |
| 08 | `.../phase-08-conditions_REPORT_16-11-26.md` |
| 09 | `.../phase-09-integrated-proof_REPORT_16-11-26.md` |

---

## Program Status Table

| Phase | Status |
|---|---|
| 0 - Pre-program (plan creation) | ✅ COMPLETE (plan set exited pre-program; first inner PVL Gate: PASS and EXECUTE authorized 17-11-26; its `phase-00-plan-set` report file is not written) |
| 01 - Identity | ✅ VERIFIED (17-11-26; owner User Confirmation "it works" on the PC; report `phase-01-identity_REPORT_16-11-26.md`) |
| 02 - Collection | ✅ VERIFIED (21-11-26; owner User Confirmation "works" on the PC 2026-11-21; report `phase-02-collection_REPORT_16-11-26.md`; code final `1cab2dac`, API certified `bc1c6660`; logon task registration post-merge, O-18) |
| 03 - Screen | ✅ VERIFIED (27-11-26; owner User Confirmation "works" on the PC 2026-11-27 after the preview in the new Paper/Dusk UI; report `phase-03-screen_REPORT_16-11-26.md`; code final `ffc3ee90`, API certified `689dfc97`; EVL PASS_WITH_CONCERNS; UI adoption O-UI-26 merge `e7dd98ed`, restyle `0eb4528c`) |
| 04 - Pair | ✅ VERIFIED (06-12-26; owner User Confirmation "It works" on the PC 2026-12-06; report `phase-04-pair_REPORT_16-11-26.md`; code final `4161679e`, EVL + review PASS at `8f88b043`) |
| 05 - Headlines | ✅ VERIFIED 09-12-26 (05a owner preview "works", PR #275 merged `916f1a58`; 05b owner preview "works" 2026-12-09, tag rules approved (Q-B9, `headline_tag_rules.json` reviewed, `a8028040`, rules hash `8de3da87`), PR #276 merged `8c12a093`, EVL + review PASS `698d99e5`; live fix github-releases rotation PR #277 merged `5c60ce53`; CI main green; open: AC-11 real 500-title sample (collect now, evaluate later), sec-submissions off until CIKs, optimism pending, GDELT rate-limited; report `phase-05-headlines_REPORT_16-11-26.md`) |
| 06 - Supply | ✅ VERIFIED (09-12-26; Stage 1 owner 28-11-26, code `31fbc4aa`; Stage 2a owner "works" 2026-12-08, PR #265 merged `5155165c`; Stage 2b owner preview "works" 2026-12-08/09, PR #271 merged `5c83316e`, CI main green, EVL + review PASS; scope Bybit borrow + CoinGecko row 8 + unlocks; OKX rejected; B-1, B-2, B-4, B-5 not built: no approved source; report `phase-06-supply_REPORT_16-11-26.md`) |
| 07 - Timeline | ✅ VERIFIED 10-12-26 (owner preview "works" 2026-12-10 on a data copy: governance REF 11.2 minimum met (ARB, AAVE, UNI), HBAR 3 + ENA 4 unlock events, 5 of 72 coins shown; owner UI decision CR-P07-6 research UI in full; PR #279 merged `8d275deb`, PR head `59b9414c` and main CI green; EVL + review PASS `59b9414c`; live `/timeline`, `/evidence`, `/pair-trading/timeline` 200 after sync to `bf6ac2f6` and owner-approved `mysite-api` restart; report `phase-07-timeline_REPORT_16-11-26.md`); post-merge live latency defect (/timeline, /evidence > 10 s web timeout) fixed by PR #282 merged `5c971d66`; live checked 10-12-26 (Timeline visible 2.8 s). |
| 08 - Conditions | ✅ VERIFIED 08-12-26 (owner preview "works"; PR #267 merged `d5fe50fd`; EVL + review PASS `7ef001aa`; report `phase-08-conditions_REPORT_16-11-26.md`) |
| 09 - Integrated proof | 🧪 evidence complete 12-12-26 (S1-S10; S9 runbook R1-R9 PASS; AC-11 PASS 27/28 = 0.964, wrong on ordinary-word coins none; PRs #287, #288; report `phase-09-integrated-proof_REPORT_16-11-26.md`); ✅ VERIFIED pending owner User Confirmation after the R9 screenshots |

Status values: ⏳ PLANNED | 🔨 CODE DONE | 🧪 TESTING | ✅ VERIFIED | 🚧 BLOCKED | ✅ COMPLETE. VERIFIED needs User Confirmation as well as evidence.

---

## Phased Delivery Plan and Implementation Checklist (Phase 0)

- [x] Umbrella plan with charter (this file)
- [x] Shared contracts REF
- [x] Blast-radius registry
- [x] Phase 01 plan
- [x] Phase 02, 03, 04, 08 plans (market worker)
- [x] Phase 05, 06 plans (evidence worker)
- [x] Phase 07, 09 plans (composition and proof worker)
- [x] Contract requests CR-05-1, CR-06-1, CR-06-2 resolved in the REF and registry and propagated to plans 02, 04, 05, 06, 09
- [ ] Single validator round over all ten plan files (see Verification Evidence); a first local round on the drafts reported no failures, the final round over the files changed since is pending
- [ ] Owner review of the plan set, including the dependency changes flagged under Join Conditions
- [ ] Outer PVL per phase plan (separate strategy call)

---

## Touchpoints

- Created by this program (all PROPOSED, exact paths in the registry): `api/{data,analytics,models,routers,tests}/pair_trading/**`, `api/scripts/pair_trading_*.py`, `api/scripts/pair_trading_seed/**`, `api/scripts/seed_e2e_pair_trading.py`, `web/app/pair-trading/**`, `web/components/pair-trading/**`, `web/lib/pair-trading/**`, `web/lib/api/pair-trading/**`, `web/lib/types/pair-trading/**`, `web/islands/pair-trading-*.svelte`, `web/e2e/pair-trading-*.spec.ts`, `deploy/pair-trading/**`.
- Existing files edited additively, one owner each: `api/main.py`, `web/components/shell/AppNav.tsx`, `web/playwright.config.ts`, `web/islands/entry.js`.
- Read only: narrative eligibility functions, `cache.py` helpers, existing guards and seeders.

---

## Public Contracts

- Unchanged: every existing route and response, including `/api/pairs*`, `/api/screener/*`, `/api/narrative/*`; the `/pairs` page; `cache.Timeframe`; the screener's 30-coin cap; narrative eligibility output; existing env names.
- New (PROPOSED): `/api/pair-trading/*` (REF section 10), the `/pair-trading` route, env names with the `PAIR_TRADING_` prefix, cache subtree `cache/pair_trading/`.
- The section keeps working if the perp trigger system is absent or later removed.

---

## Blast Radius

- Risk classes present: public API surface, new stores, external-source trust boundary, new runtime processes on the owner's PC (phases 02, 05, 06, 07).
- Size: roughly 150-200 new files across `api/`, `web/` and `deploy/`; four existing files with one-line additive edits.
- Exact per-phase paths and the forbidden list: `phase-blast-radius-registry.md`.

---

## Verification Evidence

Not run during drafting, by instruction. A first local round over the drafts was reported by the orchestrator with no failures (Current Execution State); the final round below runs once over all ten plan files after the 17-11-26 reconciliation:

```bash
# every phase plan and the umbrella: generic plan contract
node .claude/skills/vc-generate-plan/scripts/validate-plan-artifact.mjs \
  process/features/pair-trading/active/pair-trading_16-11-26/pair-trading-umbrella_PLAN_16-11-26.md \
  process/features/pair-trading/active/pair-trading_16-11-26/phase-01-identity_PLAN_16-11-26.md
# Expected: "failures": [] (add the other eight phase plan paths)

# umbrella shape, goal block length <= 4000, phase files exist
node .claude/skills/vc-generate-phase-program/scripts/validate-umbrella-artifact.mjs \
  process/features/pair-trading/active/pair-trading_16-11-26/pair-trading-umbrella_PLAN_16-11-26.md
# Expected: "failures": []

# phase stub shape
node .claude/skills/vc-generate-phase-program/scripts/validate-phase-stub.mjs \
  process/features/pair-trading/active/pair-trading_16-11-26/phase-01-identity_PLAN_16-11-26.md
# Expected: "failures": [] (repeat for each of the nine phase plans)

# umbrella execution state and phase report destinations (each takes the umbrella path as its one argument)
node .claude/skills/vc-audit-plans/scripts/validate-umbrella-state.mjs \
  process/features/pair-trading/active/pair-trading_16-11-26/pair-trading-umbrella_PLAN_16-11-26.md
node .claude/skills/vc-audit-plans/scripts/validate-phase-reports.mjs \
  process/features/pair-trading/active/pair-trading_16-11-26/pair-trading-umbrella_PLAN_16-11-26.md
# Expected: "failures": [] (no phase report exists yet; reports are written at each phase's UPDATE PROCESS)

git diff --check
# Expected: no output
```

The usage lines of the two `vc-audit-plans` validators were read on 17-11-26: each takes `<umbrella-plan-path>` as its one argument.

---

## Resume and Execution Handoff

- Selected plan file path: `process/features/pair-trading/active/pair-trading_16-11-26/pair-trading-umbrella_PLAN_16-11-26.md`
- Last completed phase: Phase 07 - Timeline ✅ VERIFIED 2026-12-10 (owner preview "works"; PR #279 merged `8d275deb`; EVL + review PASS `59b9414c`; live 200 on `bf6ac2f6`). Phases 01-08 are now all ✅ VERIFIED: Phase 05 2026-12-09 (PR #276 `8c12a093`, live fix PR #277 `5c60ce53`); Phase 06 2026-12-09 (PR #271 `5c83316e`); Phase 08 2026-12-08; Phase 04 2026-12-06; Phase 03 2026-11-27; Phase 02 2026-11-21; Phase 01 2026-11-17. post-merge live latency defect (/timeline, /evidence > 10 s web timeout) fixed by PR #282 merged `5c971d66`; live checked 10-12-26 (Timeline visible 2.8 s).
- Validate-contract status: Phase 01 Gate: PASS (17-11-26); Phase 02 Gate: CONDITIONAL (18-11-26), conditions met before EXECUTE; Phase 03 Gate: PASS (`3b0855dc`, 22-11-26; covered CR-CM-1); Phase 06 Stage 1 Gate: PASS (`2d8734ac`, F5, 27-11-26), used up; Phase 04 Gate: PASS (`1785e033`, F1, 29-11-26; covered CR-CM-1), used up; Phase 06 Stage 2a contract 08-12-26, used up; Phase 08 Gate: PASS (08-12-26), used up; Phase 06 Stage 2b Gate: CONDITIONAL -> PASS after fix cycle 1 (`e3078f3e`, 08-12-26; PVL-2B-1 granted), used up; Phase 05a and 05b Gate: PASS (09-12-26), used up; Phase 07 Gate: PASS (09/10-12-26), used up; Phase 09 pending (its contract is a placeholder)
- Supporting context files loaded: `process/context/all-context.md`, `architecture.md`, `operating-instructions.md`, `north-star.md`, `decisions.md`, `data-sources/all-data-sources.md`, `tests/all-tests.md`; `process/development-protocols/phase-programs.md`; the frozen SPEC; session research notes (historical, re-checked at each phase).
- Next step for a fresh agent: Phase 09 PVL Gate: PASS (`60f660b3`), S0 registry update done (`5ce5fb18`), next: owner ENTER EXECUTE MODE.
- Current phase: Phase 09 - Integrated proof. Phase 09 PVL Gate: PASS (`60f660b3`), S0 registry update done (`5ce5fb18`), next: owner ENTER EXECUTE MODE.
- Execute-agent start instruction: none. No phase may execute until it passes PVL and the owner says "ENTER EXECUTE MODE" for it.

---

## Current Execution State

Last updated: 06-12-26 (Phase 04 UPDATE PROCESS: Phase 04 ✅ VERIFIED, owner User Confirmation 2026-12-06 "It works: close Phase 04"; EVL + review PASS at `8f88b043` (P04EVLReview, 05-12-26), EVL Lows closed `4161679e`; report `phase-04-pair_REPORT_16-11-26.md`; owner choice next: go-live prep; new baseline below. Earlier 04/05-12-26: Phase 04 EXECUTE with owner live steps CG0, CG6 and F4 (owner go 2026-12-04); Main rulings: SectionShell mock line (R-P04-9), row-3 cap 5 pages with universe `coin_ids`; REF 16.2 row 3 measured (2 pages, 372 a month; total 8,336 of 9,500); backlog B-j perps drift to `d9987338`, B-m. Earlier 29-11-26: Phase 04 PVL Gate PASS `1785e033`, owner "ENTER EXECUTE MODE" 2026-11-29; Phase 04 RESEARCH and PLAN-SUPPLEMENT committed `d436f1de` on `claude/pair-trading-p04-pair` (from `f275e91b`); contract edits R-P04-1 to R-P04-12 applied to the REF, registry and umbrella (REF 15: R-P04-1..6, CR-P04-3, CR-P04-4); owner decisions O-P04-ACTIVITY (Q-P04-1 = A) and O-P04-TABLE (Q-P04-2 = A), Main's CR-P04-3 / CR-P04-4 (Q-P04-3 = A, Q-P04-4 = C). Earlier 29-11-26: Phase 06 Stage 1 UPDATE PROCESS: Stage 1 ✅ VERIFIED, owner confirmation 2026-11-28 (O-P06-S1-CONFIRM, condition met: item 2 and every later fix reviewed clean); EVL Run 4 PASS at code `31fbc4aa` (manual re-check list `f430a3d9` + review fix `31fbc4aa`; REF 12.1 CR-P06-MANUAL-RECHECK `1c4d25df`, `bdf96531`); owner decisions O-P06-WBT-MANUAL (WhiteBIT on the manual re-check list) and O-NEXT-P06S1 (Phase 04 next), both 2026-11-28; report `phase-06-supply_REPORT_16-11-26.md` (Stage 1 section); new baseline; registry T-P06-1 amended for the `record_status` docstring lines. Earlier 28-11-26: B-l owner = Phase 06 Stage 2, decided by Main as contract coordinator (O-BL-OWNER); registry pending transfers for Stage 2; REF 12.1 watcher decoding, status-class and run-reason rules with REF 15 sub-bullets; T-P06-1; owner decisions O-P06-S1-CONFIRM, O-P06-B01B, O-P06-XRP-ONCHAIN, O-P06-QUOTE, O-P06-WATCH-TEXT; REF 12.1, 12.5 and REF 15 CR-P06-QUOTE, CR-P06-WATCH-TEXT; backlog B-k (Ripple's current escrow statements); earlier 27-11-26: Phase 06 Stage 1 PVL refresh on the merged base, Gate PASS `2d8734ac` (F5), EXECUTE running under the owner's pre-authorization on `claude/pair-trading-p06-supply-s1`; registry R-4 append form for the job-list pin; backlog B-h covers the archive launcher; stale Phase 06 owner items closed (XRPL server and XRP in B01 answered 18-11-26); Phase 03 ✅ VERIFIED: owner User Confirmation 2026-11-27 "works" after the preview in the new Paper/Dusk UI (ports 8150/3150, copy of the pilot store); EVL PASS_WITH_CONCERNS on `689dfc97`, final `ffc3ee90`; report `phase-03-screen_REPORT_16-11-26.md`; new baseline; backlog B-j (merge order, CRLF and snapshot files with the perps branch); owner decision O-UI-26 of 2026-11-26: new UI adopted by merging the perps branch `claude/perp-rfc002-s2` at `63169177` (merge `e7dd98ed`) and restyling Pair Trading (`0eb4528c`); new merged-world baseline; registry rows for the perps-branch shared files; backlog B-h rewritten for the perp-site deployment; earlier 22-11-26: Phase 03 PVL Gate PASS `3b0855dc`, owner "ENTER EXECUTE MODE" 2026-11-22; owner answer Q-P03-5 = B in O-WORDING-03; Phase 03 contract edits R-P03-1..7 and PVL C1 applied to the REF, registry and umbrella; owner decisions O-MOCKUP-03 and O-WORDING-03 of 2026-11-21; 21-11-26: Phase 02 ✅ VERIFIED, owner User Confirmation 2026-11-21; owner decision O-NEXT-03: Phase 03 next, Phase 06 Stage 1 after it; 20-11-26: O-CG-STORE and O-CG-ENC, REF 15 CR-CG-2 to CR-CG-4, registry R-4; co-movement with BTC CR-CM-1, REF 17; 18-11-26: Phase 02 PVL conditions R-1 to R-3; Phase 06 Stage 1 replan)
Update 08-12-26 (Phase 08 UPDATE PROCESS): Phase 08 ✅ VERIFIED (owner preview "works" 2026-12-08, ports 8150/3150 on a data copy; bar-based strip real, CoinGecko parts not-collected-yet as expected). EXECUTE `6eb26b04`..`20dd4bb9`; EVL + review PASS `7ef001aa` with mutation testing (30, 26 killed, 4 survivors covered `408cdda0`, `f7617b74`); PR #267 merged `d5fe50fd`, CI main green. Gates: guards 131, pair_trading 1078/1/8, vitest 952/100, tsc/islands/next build 0, E2E 31. Live: sync-main to `09a21f70`; collector restarted 2026-12-08 20:41Z on new code (single instance, heartbeat ok); one-time CoinGecko backfill run by Main 2026-12-08 (`month_used` before 1,145 of 9,500). `collector_jobs.py` holder 08 -> 06 Stage 2. Backlog: `uvicorn-log-valueerror_NOTE_08-12-26.md` (pre-existing, all routes). Report `phase-08-conditions_REPORT_16-11-26.md`.
Completed phases: Phase 0 (plan creation); Phase 01 - Identity ✅ VERIFIED (owner User Confirmation 2026-11-17 "it works": local preview of the worktree build on the PC against a copy of the real store, 74 coins, snapshot 2026-11-11, drawer, leg selection reload); Phase 02 - Collection ✅ VERIFIED (owner User Confirmation 2026-11-21 "works", twice: data, then the reworked collection block; report `phase-02-collection_REPORT_16-11-26.md`; final code `1cab2dac`, API certified `bc1c6660`, branch head before the report `14b07830`); Phase 03 - Screen ✅ VERIFIED (owner User Confirmation 2026-11-27 "works" on the new UI; report `phase-03-screen_REPORT_16-11-26.md`; code final `ffc3ee90`, API certified `689dfc97`; EVL `36031f86`); Phase 06 Stage 1 ✅ VERIFIED (owner confirmation 2026-11-28; report `phase-06-supply_REPORT_16-11-26.md`, Stage 1 section; code `31fbc4aa`, EVL Run 4 PASS; branch `claude/pair-trading-p06-supply-s1`, not pushed, no PR). Phase 06 as a whole stays below VERIFIED until Stage 2. Phase 04 - Pair ✅ VERIFIED (owner User Confirmation 2026-12-06 "It works: close Phase 04"; report `phase-04-pair_REPORT_16-11-26.md`; code final `4161679e`, EVL + review PASS `8f88b043`, EVL record `b3873cf4`; branch `claude/pair-trading-p04-pair`, not pushed, no PR).
Update 07/08-12-26 (new session): base is `main` `f1512e4c` (freshness PR #254 merged, RFC-000..005 live; live Pair cache now `C:/Users/jamir/AppData/Local/my_site/data/cache/pair_trading`, both Pair tasks re-pointed there). Rules F-1..F-8 written (Global Constraints). New baseline on `f1512e4c`: pytest 7106 passed / 34 skipped / 13 deselected / 2 failed (pre-existing, outside Pair Trading: `test_browser_session.py::test_real_reddit_day_guard_cli_vs_worker_atomic_and_survives_restart`, `test_seed_narrative_fixture.py::test_seed_writes_what_the_manifest_says_via_the_real_readers` DuckDB "Invalid data"; single process, 57 min); vitest 924 in 97 files. Phase 06 Stage 2 RESEARCH + PLAN-SUPPLEMENT done (phase-06 plan, last section). Owner decisions 08-12-26: scope Stage 2a first (no new host); Q3 B-4/B-5 "not built: no approved source"; Q4 closed-code reason only, "review needed" -> `archive_flagged`; Q5 one line each in `test_freshness_coverage_guards.py` and `supervisor_adapters.py` granted; `SourceStatus.reason` in frozen `common.py`/`common.ts` granted; Q6 row 8 deferred until Phase 08 releases `collector_jobs.py`; Q8 display of unlock schedules and CoinGecko supply granted; Q2 docs/terms-only reading of Bybit then OKX for 2b, no DefiLlama. Archive gap 11-29..12-06 is permanent (shown as gap). Next: PVL for Stage 2a. Observed 08-12-26: `mysite-pair-collector` state Ready, not Running (owner step to start).
Update 08-12-26: Phase 06 Stage 2a ✅ VERIFIED (owner "works" 2026-12-08; PR #265 merged `5155165c`, CI main green; EVL + review PASS, fixes `0b70da4a`, `d9a560ea`, CI fix `cb4bcc91`; deviation D-P06S2a-1). B02 merged `95672a31` (PR #264; 10 coins, HBAR 3 + ENA 16 events, UNI no schedule published, SUI/ONDO not yet researched, TON symbol now GRAM; label fix `efc949d3`); PR #263 merged `e87ff03f`; budget-file fix PR #266 merged `832b1ba5` (`REPLACE_RETRY_S` 10 s, `LOCK_STALE_S` 15 s; outside process held `_budget` > 2.6 s [INFERENCE: scanner/indexer]). Go-live done: collector restarted 2026-12-08 18:16Z on the live checkout at `832b1ba5`; the collector task reads "Ready" by design (hidden launcher exits; the earlier "not running" note was wrong). Archive gap 2026-11-29..2026-12-06 permanent. Backlog B-h and B-l closed. Owner chose Phase 08 next.
Update 08-12-26 (Phase 06 Stage 2b owner answers + PVL): Q11 `bybit-margin` approved (daily, keyless, existing `api.bybit.com` share); Q12 `okx-margin` rejected (OKX API Agreement 9.4); Q13 CoinGecko public-treasury docs read once: row 8 = `GET /{entity}/public_treasury/{coin_id}?per_page=250` (companies, governments), ≤ 5 coins x 2 = ≤ 10 calls a run, ≤ 324 / month, no transaction call; steady month 8,336 (1,164 left), worst case 8,894 (606 left; supplement's 9,218 double-counted row 8); December `month_used` 1,217 on 08-12. Q10 exchange balances and Q9/Q14 staking not built; Phase 06 closes on unlocks + Bybit borrow + row 8; B-1, B-2, B-4, B-5 not built: no approved source. Contract change CR-P06-2B (REF 6, 12.4, 15, 16.1, 16.2) and registry Phase 06 Stage 2 rows written. Stage 2b Validate Contract (phase-06 plan) Gate: CONDITIONAL: PVL-2B-1 needs a grant for one `supervisor_adapters.py` line (`bybit-margin` in `_PAIR_TRADING_ARCHIVE_SOURCES`) before step 4. Owner steps after merge: collector restart (row 8), owner-PC probes, preview on a data copy (8150/3150).

Update 09-12-26 (Phase 06 UPDATE PROCESS): Phase 06 ✅ VERIFIED. Stage 2b owner preview "works" 2026-12-08/09 (data copy; borrow and treasury "not collected yet" as expected before the first run); PR #271 merged `5c83316e`, CI main green (PR head `995acebd` green). Execute `7af2a9db`..`85996655` (11, strict TDD); EVL + review PASS (fixes `12d7c0a9`, `4bcaadbe`, `3407e2cf`; 31 mutants all killed). Live: sync-main to `5c83316e` 2026-12-09 00:44; collector restarted 2026-12-09 00:00Z (single instance, heartbeat ok); first real borrow archive expected 2026-12-09 12:00 (report: "First live data: <pending>"). Holder transfers released by Phase 06 (registry). Backlog: `budget-processes-flake_NOTE_09-12-26.md` (new); `supply-e2e-off-windows-skip_NOTE_08-12-26.md` still open.
Update 09-12-26 (Phase 05 owner answers + Phase 05a PVL): owner split Phase 05 into 05a (Bybit announcements + instruments diff on the shared `api.bybit.com` share, 6 status hosts at ~10%, tagging/clustering/`pair_scope`, no-verdict, metadata only, 90-day retention, collector jobs) and 05b (approved but off: SEC two rows <= 60 rpm, Fed, CFTC, BLS, ECB, GDELT, rekt.news, github.com, api.github.com keyless, Snapshot; side lane UI; accuracy). Excluded: Binance Vision, DL News, Bithumb, OKX, Hyperliquid, GlobeNewswire, EF blog; KuCoin/Bitget off pending owner terms check; `budget.py` untouched; poll floor 60 s; `SEC_EDGAR_USER_AGENT` set as env var at 05b, value never in the repo. Contract changes CR-P05-1..CR-P05-8 (REF 15). 05a has no UI: preview = `/headlines` + status panel.
Update 09-12-26 (Phase 05a UPDATE PROCESS): 05a ✅ VERIFIED, owner preview "works" 2026-12-09 (API on a data copy). PR #275 merged `916f1a58`, CI main green (PR head `543c5f12` green). Execute `f2fba868`..`c67043fc`; EVL + review PASS (fixes `9d7970d9` instruments cursor paging up to 3 pages, incomplete -> `source_unavailable`, `FORMAT_DISABLED` arbitrum/optimism; `29238502` url as source text, CR-P05-9; `32cbe33d` mutation tests; 29 mutants, survivors killed). Gates: G1 130, G2 161, G3 1334 / 1 skipped, vitest 963 / 101, tsc/islands/next build rc 0. Probes (Main, data copy): bybit-announcements 20, instruments linear 955, kraken/coinbase/base 50, solana 30; arbitrum + optimism format mismatch -> disabled. Live: sync-main 06:32; collector restarted 05:45Z; after 15 min 6 sources ok, arbitrum/optimism `source_unavailable`; live API `mysite-api` restarted by Main with owner approval (sync-main does not restart the API when no dependency changes) -> `/headlines` 200, 18 announcements, 13 status items. Open for 05b: AC-10 refresh UI, AC-11 accuracy sample (`headline_tag_rules.json` still `proposed`, owner review), E2E, disabled-marker permanence (expiry), arbitrum/optimism real format check. Phase 05 stays 🧪 IN PROGRESS. 05b plan supplement written (phase-05 plan, last section; owner questions Q-B1..Q-B12). Backlog: `api-restart-after-merge_NOTE_09-12-26.md` (new, process gap for every phase).
Owner answers 09-12-26 (Phase 05b Q-B1..Q-B12, all as recommended): B1 CFTC approved but off ("feed disabled by publisher", daily retry); B2 BLS gets the `SEC_EDGAR_USER_AGENT` value as UA, off if still blocked; B3 GitHub releases <= 10 universe repos, list shown before build; B4 Snapshot universe spaces only, list shown before build (Optimism, Lido, ENS are not universe coins: PVL-05b-4); B5 GDELT crypto terms, English, 15 min, 75 records; B6 disabled marker 24 h expiry + one retry a day; B7 Arbitrum/Optimism parser only if incident name/status/times exist, else rows `pending`; B8 accuracy sample as committed fixtures (titles, labels, links); B9 tag rules as a one-page table; B10 SEC press + current 8-K/S-1, `data.sec.gov` row without job until CIKs; B11 reuse `pair_trading_collector` DatasetSpec; B12 grants `pair-trading.css` append, `snapshot-governance` 07 -> 05, guard lines only if tripped. Contract changes CR-P05-10..CR-P05-18 (REF 15). UA value and e-mail never in the repo.
Current phases: Phases 01-08 ✅ VERIFIED; Phase 09 evidence complete 12-12-26 (S9 R1-R9 PASS, AC-11 PASS, AC-1..AC-20 roll-up in the Phase 09 report), owner User Confirmation pending. Program at close-out.
Owner answers 08-12-26 (Phase 08 Q1-Q6): Q1 typical move next to a fee not built; Q2 row 5 `days=2&interval=daily` (confirmed against a real response on the PC); Q3 reuse `pair_trading_collector` DatasetSpec (already serves both pages; no registry edit); Q4 one line granted in each of `test_freshness_coverage_guards.py` and `freshness-coverage-guard.test.ts`; Q5 one-time 76-call backfill right after the merge, 1.5 s spacing; Q6 200-bar average, 30-bar window, 20-bar lookback accepted; T0 read-only live measurement approved. T0 08-12-26 (phase-08 plan R8-10): 1h/4h 200-bar average computable on every series, 1d short for HYPE/GRAM binance series; `trade_count` from binance/kraken, bybit none (9 bybit-only coins); CoinGecko `month_used` 1,126 (December projection 7,147 of 9,500).
Update 09-12-26 (Phase 05 UPDATE PROCESS): Phase 05 ✅ VERIFIED (05a + 05b). 05b owner preview "works" 2026-12-09; owner approved tag rules (Q-B9; `headline_tag_rules.json` status reviewed, `a8028040`, rules hash `8de3da87`). PR #276 merged `8c12a093` (head `a8028040` CI green), CI main green. EVL + review PASS `698d99e5` (EVL-05b-1 Medium UTF-16/32 NUL-byte bypass of the DOCTYPE/ENTITY check fixed; EVL-05b-2 Low Arbitrum notice url http(s) check; 31 mutants, 5 of 6 survivors killed, 6th equivalent); CFTC UA fix `ddcd7fcc` (D-P05b-3). Gates: G2 416, G3 1605 / 1 skipped, vitest 976 / 102, tsc/islands/next build 0, Pair Trading E2E 46 passed (`chart-comparison.spec.ts:51` equities hydration timeout, outside the diff). Live: sync-main to `8c12a093` 12:56; collector + `mysite-api` restarted with owner approval 12:11Z; all sources ok except gdelt-crypto `rate_limited` (24 h marker) and github-releases `budget_exhausted` -> rotation fix PR #277 merged `5c60ce53` (CI main green), collector restarted, github-releases `last_success_at` 2026-12-09T13:19:23Z; headlines API 178 items. Phase 06 live confirmed 2026-12-09: bybit-margin first sample (BTC borrowable, hourly 5.52e-7), treasury BTC companies 181 / governments 13; archive task 12:00 LastTaskResult 2 (cause not checked). `SEC_EDGAR_USER_AGENT` set as Windows user env var (value never in the repo). Backlog: `per-run-burst-vs-share_NOTE_09-12-26.md` (new), `e2e-seed-time-of-day-drift_NOTE_09-12-26.md`, `api-restart-after-merge_NOTE_09-12-26.md`.
Update 10-12-26 (Phase 07 UPDATE PROCESS): Phase 07 ✅ VERIFIED. Owner preview "works" 2026-12-10 (data copy, real data: governance coverage ok for ARB, AAVE, UNI = REF 11.2 minimum met; UNI 1 vote in window; HBAR 3 + ENA 4 unlock events; 5 of 72 coins shown). Execute `5f22c438`..`e27ba98f` (10 commits); EVL + review PASS `59b9414c` with UI polish (Dusk via `data-board-surface` comparison, collision-free labels, gap labels once per row, conditions as one lane); fixes `2f618c12` (URL window outside span), `21f84ef3`, `7d4bc058` (mutation tests). Gates: API 1732 / 1 skipped, vitest 1037, tsc/builds 0, E2E 53. PR #279 merged `8d275deb`; PR head `59b9414c` and main CI green. Deviations D-P07-1 (screen spec nav pins), D-P07-2 (SectionShell/PairView pins), the freshness guard line; Info: moved votes show once, as first stored. Two 429 rate-limit interruptions during the phase (models never switched). Live: sync-main blocked 07:58-14:17 2026-12-10 by an untracked owner folder in the live checkout (`process/general-plans/active/external-heartbeat_10-12-26/`, preserved byte-identical via PR #280 merged `bf6ac2f6`, deleted from the live checkout by Main on explicit owner instruction); sync 14:17 to `bf6ac2f6`, web rebuilt and serving 14:19; `mysite-api` restarted by Main with owner approval; live `/api/pair-trading/timeline`, `/api/pair-trading/evidence`, page `/pair-trading/timeline` 200. Collector not restarted (no job change). Backlog: `live-checkout-untracked-blocks-sync_NOTE_10-12-26.md` (new). Holder releases in the registry (Phase 07).
Owner answers 10-12-26 (Phase 09 Q1-Q7): Q1 no `pair_trading_probe_all.py`, existing probes from a written runbook; Q2/Q3 VERIFIED blocked only by AC-11 (real sample: 827 headlines in the live store on 2026-12-10, 500 drawn with a fixed seed from a read-only copy of `items-2026-12.json`; owner checks a 50-row table of titles + tags, agent labels the rest blind against the reviewed rules `8de3da87`; shares recorded, pass = zero wrong tags on ordinary-word coins, SPEC sets no share threshold), AC-19 and AC-20 green, and no live source unavailable without a named reason; all other gaps accepted as known; Q4 full pytest once vs a baseline saved at branch start; Q5 CoinGecko probes only while `month_used` + probe calls <= 9,000 of 9,500; Q6 context text proposal only; Q7 one agent per step, Opus only, independent EVL.
Current loop step: Phase 09 UPDATE-PROCESS (12-12-26): S9 evidence and program close-out written; waiting on the owner User Confirmation for Phase 09. Folders stay in `active/` until then. Earlier: Phase 09 PVL Gate: PASS 10-12-26 (`60f660b3`); S8 gates on `31429292`.
Merge order (O-UI-26): `claude/pair-trading-p03-screen` contains the commits of the unpushed perps branch `claude/perp-rfc002-s2`, so Pair Trading can reach main only together with or after that branch.
Line endings (O-UI-26): perps commit `63169177` stores about 75 files with CRLF while this branch keeps LF; unless one side is normalised before the branches meet again, those files will show as whole-file conflicts. The perps session is to be told (Main).
Live site (since 2026-11-26): runs from the perps worktree `C:/Users/jamir/Documents/my_site-perp-stance-s1` (branch `claude/perp-rfc002-s2`, unpushed) through `%LOCALAPPDATA%/my_site/perp-site/start-api.ps1` and `start-web.ps1` (Task Scheduler `mysite-api`, `mysite-web`), with production data from the owner checkout's `api/data` (cache root `C:/Users/jamir/Documents/my_site/api/data/cache` unless `CacheRoot` is set). Pair Trading goes live when that deployed branch contains it (backlog B-h).
Validate-contract status: Phase 01 Gate: PASS (inner PVL 17-11-26); Phase 02 Gate: CONDITIONAL (18-11-26), met; Phase 03 Gate: PASS (`3b0855dc`, 22-11-26; F1, F2; covers CR-CM-1); Phase 06 Stage 1 Gate: PASS (`2d8734ac`, F5, 27-11-26; C1 and C3 closed), Stage 1 ✅ VERIFIED 28-11-26; Phase 04 Gate: PASS (`1785e033`, F1, 29-11-26; covers CR-CM-1), ✅ VERIFIED 06-12-26; Phase 08 Gate: PASS (08-12-26, PVL-F1..F5), ✅ VERIFIED 08-12-26; Phase 06 Stage 2a and Stage 2b contracts 08-12-26 used up, Phase 06 ✅ VERIFIED 09-12-26; Phase 05a Gate: PASS (09-12-26, PVL fix cycle 1), used up, 05a ✅ VERIFIED 09-12-26; phases 05b (supplement written, PVL pending), 07, 09 pending
Program Net Gate: PASS on evidence (12-12-26, AC-1..AC-20 PASS with accepted gaps); final once the owner confirms Phase 09.
Phase 01 commits: code `9d424f0a`; review fixes `2f51f623` (M1-M2, m1-m9, independent Opus review, no blockers); G6 registry `c3792419` (owner "approve as proposed" 2026-11-17; 122 verified / 308 unverified / 0 legacy; `status: reviewed`); EVL PASS `5a4e404c`; EVL delta PASS `c4ece126`; process commits `9ae2a848`, `ca4d411a` and the Phase 01 report commit.
Phase 01 evidence: baseline on `149a6c91` pytest 3905/6/5, vitest 67/642, E2E baseline failures `narrative.spec.ts:267`, `narrative.spec.ts:376`, `screener.spec.ts:59`; no failure beyond baseline at EVL and EVL delta. Probe re-run 2026-11-17T04:00:21Z-04:19Z, 0 errors (`api/data/cache/pair_trading/identity_probe/2026-11-17/report.md`). G7 2026-11-17T15:49:54Z on `ca4d411a`, read-only on a copy of the real store: parity 74 = 74 `match: true`, snapshot 2026-11-11, narratives 2026-10-18, `payload_problems` [] on `/universe` and `/section`.
Owner decisions 17-11-26 (first batch): perp identity rule deferred to Phase 02 research (D-PT-PERP); EURC passes narrative eligibility, noted for the narrative section owner, Pair Trading keeps mirroring.
Owner decisions 17-11-26 (Phase 02 batch):
- D-PT-2: B, separate process with its own Windows logon task.
- D-PT-4: A. 1m 31 days, 15m 90 days, 1h 2 years, 1d all.
- P-PT-INV: "Only the deployed site API, the attention collector and the perps collector on this PC. No VPN or exit node."
- Shares: Binance spot 1,200 of 6,000 weight/min; Bybit 50 of 600 requests per 5 s; Bitstamp 600 of 10,000 requests per 10 min.
- P-PT-FX: Bitstamp `usdtusd` and `usdcusd` after a one-time no-retention probe of 1m trade coverage. A quote under 90% uses Kraken; no peg.
- Approved (collect, retain, display): `binance-spot`, `bybit-spot`, the conversion source. Perp bar sources wait for the perp rule.
- D-PT-PERP: "go ahead" with the index-constituent rule; Hyperliquid only through `price-consistency` as a second venue.
- The probe fix is approved before Phase 02 builds: per-exchange CoinGecko tickers, Hyperliquid quote, the missing coin, re-run, owner re-approves only the differences.

Owner decisions 17-11-26 (Phase 06 batch, recorded in the REF and here only): supply input CoinGecko `/coins/markets` with a free Demo key (env `PAIR_TRADING_COINGECKO_DEMO_KEY`, set by the owner in the private env); `retain_raw` = no; daily run 12:00 local with catch-up; DefiLlama's undocumented emissions file rejected.
Owner decision 18-11-26 (Phase 06 unlock source, B-11 resolved): owner-curated schedule files `api/data/pair_trading/unlock_schedules/<coin_id>.json` (row `curated-unlock-schedules`), the cited-page watcher (`unlock-page-watch`) and the XRPL escrow check (`xrpl-escrow`, server pending S1-0.7). CR-06-2 withdrawn.
Owner decision 19-11-26 (CoinGecko free plan, REF 16; Demo key set as Windows user env `PAIR_TRADING_COINGECKO_DEMO_KEY`): rows routed 1 and 4 -> 06 Stage 1, 2 and 3 -> 04, 5, 6 and 7 -> 08 (row 5's aggregate price shown in the coin list by 08), 8 -> 06 Stage 2, 9 -> 02 (already in its EXECUTE); attribution component -> 03. `collector_jobs.py` holders 02 -> 06 Stage 1 -> 04 -> 08 -> 06 Stage 2. Phase 06 Stage 1 Validate Contract needs a PVL refresh for rows 1 and 4. Phase 02 plan not edited (EXECUTE running); its ledger builds the `api.coingecko.com` row. Backlog: `coingecko-trending-narrative_NOTE_19-11-26.md`.
Owner decision 20-11-26 (co-movement with BTC, CR-CM-1, REF 17): build it; Screen chart tab, list columns and drawer block in Phase 03 (new `co_movement.py`, `/screen/co-movement`, `/screen/co-movement/grid`, selection parameters `chart` and `cm`); legs' beta and residual volatility, pair spread volatility (trailing 30 days) and BTC exposure at the split in Phase 04 (`/pair/context` extended). Defaults 1h x 30d, 7d and 90d context with BTC's own volatility, 80% coverage rule. Shared-file holders: `CoinTable.tsx` 01 -> 03 -> 08; `CoinDetail.tsx` 01 -> 03 -> 06 Stage 2. Phase 03 and 04 Validate Contracts marked "needs PVL". Research candidate RC-CM-1 (direction re-test after six months of own bars), backlog B-g. SPEC not edited. Phase 02 plan not edited (EXECUTE running).
Owner decisions 20-11-26 (CoinGecko storage, Phase 06 Stage 1 Q-CG-1 and Q-CG-2; REF 15 CR-CG-2, CR-CG-3, CR-CG-4; registry R-4): O-CG-STORE "pragmatic" (current values refreshed at least daily and `stale` past 24 h; dated history stamped "via CoinGecko"; newest profile only; row-1 snapshots pruned after 48 h; rows 2, 4, 8 now daily; row 5 daily latest price for no-market coins; budget 8,150/month before row-2 paging, ~1,350 under the 9,500 cap, row-2 paging to be measured by Phase 04); O-CG-ENC "dpapi" (DPAPI per-user encryption in `coingecko_store.py`, decrypt failure = `source-unavailable`, "stored CoinGecko file unreadable"). REF 16.3 aligned with Phase 02 O-10: the manual identity-probe script may run keyless at a 15 s pause, collector jobs never call CoinGecko without the key. C4 closed in the registry: `test_collector.py::test_the_committed_job_list_is_explicit_and_ordered` is a shared-entry assertion with the `collector_jobs.py` holder chain 02 -> 06 Stage 1 -> 04 -> 08 -> 06 Stage 2; Phase 02 hand-off: restart the collector after a pull that adds job lines. CoinGecko step text of phases 04, 06 and 08 updated; Phase 06's Validate Contract section not edited: its validator re-checks CR-CG-2 to CR-CG-4 and R-4. Phase 02 plan not edited (EXECUTE running).
Phase 02 evidence: baseline on `559d1664` pytest 4028/6/6, vitest 71/704, E2E 46 passed + 3 baseline failures; exit pytest 4228/6/8 at `bc1c6660`, vitest 72/721 and E2E exactly the 3 baseline failures at `1cab2dac` (flaky `narrative.spec.ts:192`, `screener.spec.ts:79`, `:102` shown passing alone on base and head); EVL PASS at `1cab2dac`. H2 `C:/Users/jamir/Documents/my_site-pair-trading-cache/pair_trading/probe_bars/2026-11-20/bars-162939/report.md`; H3 `C:/Users/jamir/Documents/my_site-pair-trading-cache/_h3/` (peak api.binance.com 136/1,200, api.bybit.com 12/50, api.kraken.com 8/10, api.coingecko.com 35/50; exit 0). Owner decisions O-1..O-19 in the Phase 02 plan.
Entry still open:
- Phase 06 Stage 1 (✅ VERIFIED 28-11-26, code `31fbc4aa`), still open after acceptance: S1-H7, the archive task registration and pilot archive copy (owner HARD STOP, post-merge, B-h); S1-G3 curation batches B02-B08 (with the hand re-check of `whitebit.com/wbt`, on the manual re-check list since 2026-11-28, and the watcher and XRPL review items); the six B01b coins first archived 2026-11-29; status reason not on the panel (B-l, Stage 2). WhiteBIT question closed 2026-11-28 (O-P06-WBT-MANUAL). Answered 18-11-26: XRPL server `xrplcluster.com` approved (`s2.ripple.com` fallback only) and XRP in batch B01. Demo key: set 19-11-26.
- B-i (Phase 02's, watch): cold `/collection` 8.2 s at Phase 03 P4 and 10.0 s on the owner's cold dev preview 27-11-26, at the 10 s web timeout. Fix in the B-h runbook: copy the pilot data with file times kept (robocopy /COPY:DAT /DCOPY:T) or run bar_store.rebuild_summaries() once after the copy, before the first page load.
- Merge with the perps branch (B-j): Pair Trading reaches main only with or after `claude/perp-rfc002-s2`; ~75 perps files (4 shared) are CRLF there and LF here; ~240 bot data-snapshot files of 15-16 Nov ride in this branch's diff against `63169177`. Main to coordinate line-ending normalisation with the perps session before the branches meet again.
- Go-live owner steps for Phase 02 (O-18, B-h rewritten 27-11-26 for the perp-site deployment): once the deployed branch contains Pair Trading, copy the pilot cache data into the live cache root with file times kept and register the collector logon task from the same deployed code and cache root the live API uses (owner HARD STOP); `start-pair-collector.ps1` first needs a `RepoRoot` / `CacheRoot` option or a perp-site-style launcher (future task).
- Phase 04 - Pair (✅ VERIFIED 06-12-26, code `4161679e`), still open after acceptance: K7 two-quote case proven on the seed only (no real cross-quote pair); three recorded private calls (`co_movement._validate`, `_Ctx`, `sources._read_status`); CoinGecko activity has no history (O-CG-STORE); `funding_rate` unit inferred, `basis` unit not pinned; CoinGecko budget measured 8,336 of 9,500 a month (row 3 two pages, 372; worst case at the 5-page cap 8,894); B-i also slows the Pair view's status panel (cold `/collection` ~8 s).

Backlog: `process/features/pair-trading/backlog/` B-a..B-m plus the 08-12-26 note `supply-e2e-off-windows-skip_NOTE_08-12-26.md` (Low, still open), the 09-12-26 note `budget-processes-flake_NOTE_09-12-26.md` (Low, watch) and the 09-12-26 note `api-restart-after-merge_NOTE_09-12-26.md` (Medium, process gap: owner-approved API restart after every merge that changes API code). Closed 08-12-26: B-h (go-live done), B-l (status reason on the panel, Stage 2a). Open: B-m (screener reads Pair Trading bars, 05-12-26) and the rest.
Model: all phase work ran on Opus 5.5 (owner removed Fable from all roles).
Contract changes since first draft: CR-PT-02-1 (`collector_jobs.py` shared entry file), CR-PT-02-2 (`identity.json` `references` block), CR-PT-03-1 (late-start rule on the anchor's own date), CR-PT-04-1 (notional `n`), Phase 07 composer pins (REF 11.4), all 16-11-26; CR-05-1 (venue-host shares in `budget_shares.json`, REF 9), CR-06-1 (supply-input candidates and rules, REF 6 and 12.1), CR-06-2 (`unlock_annotations.json`, REF 12.3; withdrawn 18-11-26), CR-PT-02-3 (perp identity rule and evidence method `price-consistency`, REF 5 rules 9-10), CR-PT-02-4 (Hyperliquid quote correction and identity probe v2 with the probe and `coins` block transferred 01 -> 02, REF 5 rules 11-12), all 17-11-26; on 18-11-26 REF sections 6, 12 and 13 for the curated unlock source, and R-1 to R-3 from the Phase 02 PVL (registry shared entry for four Phase 01 assertions, Phase 02 test rows, `conversion` family and back-off lengths; REF 15); on 19-11-26 CR-CG-1 (CoinGecko free plan, new REF section 16 and REF 6, 9, 12.1, 13, 14, 15); on 20-11-26 CR-CM-1 (co-movement with BTC, new REF section 17 and REF 2, 3, 7, 10, 13, 15), and CR-CG-2 (refresh, retention, cadences, budget), CR-CG-3 (DPAPI encryption at rest), CR-CG-4 (REF 16.3 keyless rule aligned with Phase 02 O-10) and R-4 (registry job-list pin, default order) (REF 12.1, 15, 16). None open.

Loop step values: RESEARCH | INNOVATE | PLAN-SUPPLEMENT | PVL | EXECUTE | EVL | UPDATE-PROCESS
Orchestrator rule: read "Current loop step" and "Validate-contract status" before spawning any subagent. Never spawn an execute agent when the loop step is RESEARCH, INNOVATE, PLAN-SUPPLEMENT or PVL, or without the owner's explicit "ENTER EXECUTE MODE" for that phase.

## Program Close-out (12-12-26)

- Phases 01-09 done. Phases 01-08 ✅ VERIFIED with owner User Confirmation; Phase 09 verified on evidence, pending
  owner confirmation after the R9 screenshots (Main's headless walk 12-12-26, 0 JS errors).
- AC-1..AC-20 roll-up with evidence: `phase-09-integrated-proof_REPORT_16-11-26.md` (sections S9, AC roll-up, Known gaps).
- Accepted known gaps: SEC CIKs; Optimism pending; GDELT rate limits; two-quote case seed only; unlock curation
  21/~74; perp sources pending; supply families not built; slow `/collection` and cold requests (F-9-2); unlock
  archive gap 2026-11-29..12-06; rule set vs universe drift (`hash-2`, `sofiusd` untagged; 7 rule coins outside the
  universe); headline miss share 0.47; B-m; E2E seed drift; API restart after merge; untracked files blocking sync;
  `pairs.spec.ts` stale.
- Next program: Pair Trading UI upgrade, a separate program with an owner-provided spec (briefing package
  `C:/Users/jamir/Documents/pair-trading-ui-briefing/`); F-9-2 is its input.
- Archive: folders stay in `active/` until the owner confirms Phase 09; UPDATE PROCESS then moves them.

---

## Validate Contract

(placeholder — vc-validate-agent writes this section before EXECUTE)
