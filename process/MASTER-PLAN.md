---
name: master-plan
description: "Single board and task registry for my_site: one row per task with status, dependencies and where the evidence is. Maintained only by the Master Planner session. At most 19,000 bytes."
date: 24-12-26
metadata:
  node_type: root
  type: master-plan
  read_when: "starting any planner session; deciding what to work on next; before creating a new plan artifact or spawning a worker"
---

# my_site — Master Plan (board and task registry)

**Last verified:** 2026-12-24 ~15:30 UTC for rows P15 to P19 (`origin/main` `8fa7200b`). Other rows keep their earlier verification: 2026-12-07 for P12 to P14, October and early November for the rest.

**This file is the one board.** Each task has one row; details live in its task folder. The full rows with every evidence cell, as they stood before this file was shortened, are word for word in `process/archive/master-plan-archived-rows_22-12-26.md` (below: "archive 22-12"). Rows T119-T224 and W8c2-W8g: `process/MASTER-PLAN-board-2_29-10-26.md` ("board 2"). Protocol: `process/development-protocols/master-planner.md`. Direction: north-star.md. State: current-state.md.

## Rules in one screen

- **Writer:** only the Master Planner session edits this file. Workers request updates in report headings 9 and 10.
- **Status vocabulary:** `proposed, approved, queued, in_progress, review, accepted, archived` plus `blocked, failed, cancelled, needs_input`. A status stronger than `review` needs independent evidence (an independent review report, CI on the merge SHA, vc-tester, or the owner); a merge alone is `review`. `UNVERIFIED` = not re-checked.
- **IDs:** `T#` historical tasks, `R#` recovery program, `P#` programs and product tasks. `Prio` is H / M / L. Test tiers are RT0-RT4 (operating-instructions.md).
- **Lanes:** max 3 concurrent worker sessions, excluding the Master Planner. Owned globs never overlap; shared files have one owner at a time.
- **`approved`** = standing EXECUTE consent for that task only.
- **Size:** evidence cells stay short and link to the report. When a row grows, move its text to the archive, never delete it.

## Active lanes

At 24-12-26. The owner merges every PR; agents never push `main`.

- **Pair Trading (P16):** built and live. Waits on the owner's own test.
- **Narrative (P17):** live on the v4 weights. New sources are filling up; checks on 25 and 27-12-26.
- **Big upgrade (P18):** Step R phase R1 merged (#362); live check follows. Step Q E-1 PR 1 built (PR #363, agy).

## Registry

Columns: ID · Objective · Prio · Status · Open points and risks · Evidence and location. Worker, branch, test and cost cells: archive 22-12.

### Programs and product tasks

| ID | Objective | Prio | Status | Open points and risks | Evidence and location |
|---|---|---|---|---|---|
| P1 | Pipeline completeness: scheduled refresh jobs, atomic writes, cron timing | M | review | The GitHub data jobs it built were removed later (D-36) | PR #11; `active/pipeline-completeness_28-09-26/` |
| P2 | Deployability: home PC plus Tailscale | M | review | Verifiable on the owner's PC only | PR #10; `active/deployability_28-09-26/` |
| P2b | Stale-build guard | M | superseded by R12 | - | R12 |
| P3 | UI Direction D | M | review | No visual acceptance recorded (same as T14) | PR #9; `active/ui-shell_28-09-26/` |
| P4 | Realignment: verdict code out, screener groups, 30-coin cap, spaghetti, 15-minute refresh | H | in_progress | Batches 1-5 merged (T32-T51). S10 optional, not started. PC probes pending | `active/personal-tracker-realignment_02-10-26/` |
| P5 | Narrative baskets: My baskets, attention score, Discovery tab | H | review (merged) | Owner live probes; X key and caps in private env | T68-T93; `active/narrative-baskets_02-10-26/`; D-17..D-20 |
| P6 | LSE equities page with Add button, private-use note | M | review | P-S9-2 (real-close timing on the PC), P-S9-3 (phone, iPad); backlog `equities-known-gaps_NOTE_13-10-26.md` | PRs #54-#60; `active/screener-batch5-equities_12-10-26/` |
| P7 | Guard tests for the pytrends partial-hour fix and the nightly archive | M | proposed | Depends on P4 | BASKETS SPEC, Decision 16, AC-25 |
| P8 | Human-confirmed market framework | M | proposed, PAUSED by owner 14-10-26 | The owner first decides which input fits which timeframe. Its exception text (labelled D-15 in the SPEC) is renumbered on resume | PR #63; `active/market-framework_13-10-26/` |
| P9 | Data integration tooling: REA wrapper, Scrapling tiers 1-3 | M | approved (owner 14-10-26), built and merged | BTC-HIST open; owner probes AC-16, 17, 20 pending; tiers 2 and 3 not proven live | T53-T67, PRs #66-#95; D-15, D-16; `active/data-integration-tooling_13-10-26/` |
| P10 | Weighted attention signal and tradeable universe | H | in_progress, continued by P17 | U5 UNVERIFIED. W4 to W7 were proposed, not approved. Confirm the scheduled checks `trig_01L2U9sNDtrJ59DCjvXYdBVG` (18-01-27 calibration) and `trig_015hASBMDARhqyxofVKv3Ghd` (18-04-27 suggestions) still exist | T95-T118 below, T119-T221 on board 2; D-22..D-28; specs in `active/narrative-baskets_02-10-26/` |
| P11 | BTC daily momentum: calculation plus BUY/SELL markers on the BTC legs chart | H | review | The chart is off `/screener` since D-35 and its code stays. Check who else reads the `signals` field before changing it | PRs #241 (T222), #242 (T224), #243 (T223); D-32; `active/btc-momentum-signals_02-11-26/` |
| P12 | Data freshness, self-healing, single checkout (`RFC-000`-`RFC-005`) | H | archived | Multi-week sleep and wake soak not recorded | `process/general-plans/completed/data-freshness-self-healing_04-12-26/` |
| P13 | `/onchain` quant workbench and chart redesign | H | archived | `new_addresses`, `solana`, `bnb`, `tron` are placeholders, out of scope | `process/features/onchain-activity/completed/onchain-quant-workbench_07-12-26/` |
| P14 | LLM narrative onboarding and PC-only data collection | H | archived | `test_browser_cdp` flaky when last read | PRs #255-#259, #261; D-36..D-38; `narrative-mindshare/completed/llm-narrative-onboarding_07-12-26/` |
| P15 | Pair Trading research workspace, Phases 01-09 | H | accepted (owner 12-12-26) | Accepted gaps are in the Phase 09 report | PRs #283-#288; `pair-trading/active/pair-trading_16-11-26/` (stays there: data files and code cite its path) |
| P16 | Pair Trading UI upgrade and Timetable v2 | H | review | Built, merged and live. Waits on the owner's own test. `/evidence` takes 3 to 6 s; fingerprint cache is an owner decision; watch E2E TT-65. Older owner checks (D-9 Brussels time, Slice 2 Step 13 render, `share-above-average` cold read, 14 B03 placeholder rows, CRO vote): archive 22-12 | PRs #295, #296, #298, #299, #302, #305, #307, #309, #313, #315, #317; close-out fixes #320-#328, #331; `pair-trading/pair-trading_CLOSEOUT_19-12-26.md`; both task folders stay in `active/` for the same reason as P15 |
| P17 | Narrative zero-cost pipeline P0-P5, then live finish | H | in_progress | v4 weights live since 20-12-26. Open: extra YouTube and Farcaster channels (owner approves), TikTok for every coin (25-12), first calibration run (27-12), first read-out after 18-01-27, `narrative.spec.ts` on the owner's PC. No automatic calibration before several weeks of data after 27-01-27 (owner) | P0-P5: #297-#316; live finish: #329, #330, #332-#337, #341-#344, #354, #357; `narrative-mindshare/narrative_CLOSEOUT_20-12-26.md`, `narrative-mindshare/active/narrative-zero-cost-pipeline_08-12-26/` |
| P18 | Big upgrade: Steps R, O, 1 to 12, V, momentum factor, Linux server, then Step Q (UI check) and Step C (cleanup) last | H | in_progress | R1 built: `api/data/reliability/`, D-48 and D-50 recorded, `retirement-ledger.md` created; its live check runs 1 h and 24 h after the merge. Checks `unit-shift`, `jump`, `shrunk` count in shadow (TR-1). Step Q E-1 PR 1 (#363): `test-base.ts`, `humanClick`/`humanHover` + `Anchor here` fix, 5 unlisted specs, inventory/skip guards, D-51 recorded, `TQ-0` in ledger. D-39 to D-47, D-49, D-52 approved, recorded with the first build PR that needs each. DuckDB pin moved to 2.0.1 LTS (`duckdb>=2.0.1,<2.1`, rules in `test_duckdb_2_rules.py`), the step before Step 1. No new PLAN without the owner's approval. Budget cap 5 USD a month. Change all spec branches together. Built early: MF-1a archive (#338, #340), V-0a option-mark archive (`direction_option_marks`, BTC/ETH every 4 h, private research only), Step 12A archive (#339; waits for the owner's `accounts.json`) | Start: `process/context/planning/big-upgrade-map.md` (order, spec files, how to read them) |
| P19 | Ops follow-ups | L | proposed | `watch-api.ps1` restarts the API during its ~3 minute start-up; old `claude/*` branches (Step C, phase C5, handles them) | Draft on `claude/project-thread-tz4t6a`: `process/handover_18-12-26/project-files/ops_16-12-26/watch-api-grace_DRAFT_16-12-26.md` |

Paths without a leading folder: `active/...` is under `process/general-plans/`, `pair-trading/...` and `narrative-mindshare/...` under `process/features/`. P11's folder is under `process/features/charting-indicators/`.

### Recovery program (master-planner-recovery)

Finished rows R1-R3, R5-R7, R13 and R14: `process/archive/index.md` and `process/general-plans/completed/master-planner-recovery_02-10-26/`.

| ID | Objective | Prio | Status | Open points | Evidence and location |
|---|---|---|---|---|---|
| R4 | master-planner.md protocol and templates | H | review | Branch deletion unverified | `b78e652` |
| R8 | Test policy into all-tests.md | M | review | Needs the owner's Gate 4 acceptance | `753db23`; operating-instructions.md, all-tests.md |
| R9 | Housekeeping, approved items only (H1-H10) | L | proposed | Owner 03-10-26: H2 = T20, H8 = T16, H1 declined (T17), rest deferred. Step C takes over what is left | backlog `gate5-deferred-candidates_NOTE_03-10-26.md` |
| R10 | Deploy path doc and stale-build guard proposal | M | proposed | Gate 5 | RECOVERY section 8 |
| R11 | Archive index and session triage | L | proposed | Gate 5 | `process/archive/index.md` |
| R12 | Deploy fixes: kill by port, stale-build guard, smoke check | M | accepted with known gaps | Two smoke branches are tested by shape only | PRs #45, #48; `process/general-plans/completed/r12-deploy-fixes_03-10-26/` |

### Historical tasks

| ID | Objective | Prio | Status | Open points | Evidence and location |
|---|---|---|---|---|---|
| T1, T1b, T13 | pytrends partial-hour fix and CI workflow | H / M | accepted | - | PRs #6-#8; archive 10-10 |
| T2, T6 | Not present in any revision | — | n/a | Numbering gaps, not invented | - |
| T3 | narrative-v2 | H | review | AC-14 walkthrough outstanding; page since replaced by P5, P10, P17 | PR #7; `narrative-mindshare/completed/narrative-v2_25-09-26/` |
| T4 | Reddit secrets, or drop Reddit | M | needs_input | Owner: leave for now. Reddit comes in through Monid since #334 (P17) | archive 22-12 |
| T5 | `/pairs` automation | M | review | Not VERIFIED | PR #11 |
| T7 | narrative-dashboard v1 closeout | M | needs_input | 2 PENDING review decisions, AC-3, AC-12; owner's PC only | `narrative-mindshare/completed/narrative-dashboard_24-09-26/` |
| T8-T10, T17, T24, T25 | Housekeeping | L | cancelled / superseded / accepted | T17 = `.agents/skills` symlink, declined | archive 10-10 |
| T11 | Lying plan status strips | L | review | PR #5 fix UNVERIFIED on main | R13 `448b10c` |
| T12 | Equity provider decision | M | superseded in part by P6 | LSE ADOPT-WITH-LIMITS, private use | `process/general-plans/completed/lse-data-verification_17-09-26/VERDICT.md` |
| T14 | UI shell | M | review | No visual acceptance recorded | PR #9; `active/ui-shell_28-09-26/` |
| T15 | Adapter provider-term flags | L | proposed | Demoted 02-10-26 (personal use) | RECOVERY Q7 |
| T16, T18-T20, PERF, T29-T31 | README, dead helpers, stale plans, tsbuildinfo, perf baselines, small fixes | L | archived | - | archive 10-10 |
| T21 | `cache.py` refactor | L | proposed | Low value; six near-identical path/read/write triplets | archive 22-12 |
| T22 | Cache-isolation trap in tests | L | proposed | Not a live bug | archive 22-12 |
| T23 | Reconcile branches | M | in_progress | Step C, phase C5, takes over | RECOVERY section 7 |
| T26 | pytrends 0.0 questions; confirm RFC-1 gating marks them `insufficient` | M | needs_input | `layer 2 crypto`, `l2s`, `pytrends-blended/rwa` | archive 22-12 |
| T27 | Snapshot cron timing | M | review | Moot: no data jobs on GitHub since D-36 | PR #11 |
| T28 | Non-atomic parquet writes | H | review | `etf_flows` write still non-atomic (backlog) | PR #11 `ba82986` |
| T32-T40, T42-T44 | Screener batches 1-4 and zoom fix | H / M | review (T39, T44 accepted) | PC probes pending | P4; archive 21-10 |
| T41, T45-T48 | Screener layout UI (S5b), equities batch 5 | H | review | See P4 and P6 | PRs #51, #54-#57; approvals log in the archive index |
| T49 | LSE adapter live-shape fix | H | review | No live call run by an agent | PR #58 |
| T50 | Market-hours refresh worker, equities freshness strip | H | review | 30/60 minute constants unmeasured (P-S9-2) | PR #59 |
| T51 | Equities catch-up after downtime | M | review | No independent tester (owner's decision) | PR #60 |
| T53-T67 | Data integration slices | M | review | See P9 | PRs #66-#95 |
| T68-T87, T90-T92 | Narrative baskets slices | H | review | See P5 | archive 21-10 |

### Weighted signal and universe tasks (T88-T118)

`review` = merged, not independently reviewed or EVL-gated. Costs: `process/archive/master-plan-archived-rows_29-10-26.md`.

| ID | What | Status | PR / evidence |
|---|---|---|---|
| T88, T89, T93 | P5 refresh fix, verifier fix, extra hardening | review | #124, #125, #129 |
| T95, T97, T109, T116 | Report-only: discovery data check, sources audit, reviews | review | report only |
| T96, T98, T99, T101, T102 | Discovery lag fix, weighted-signal SPEC, wiki articles, W1 scoring, title checker | review | #131-#135 |
| T100 | Trends backfill (original); T100a, T100b, T100c merged, see board 2 | proposed | - |
| T103, T104, T105, T106, T107 | W2 history endpoint, W3 chart, W9 frozen snapshots, Discovery table, chart panels | review | #136-#140 |
| T108, T111, T112 | universe-narratives SPEC, PLAN, VALIDATE | review | #141-#143 |
| T110 | Small fixes on #140 | review | `d434621` |
| T113, T114, T115 | U1 narratives file, U4 symbol source, U2 exclusions | review | #144-#146 |
| T117 | Independent review of T115 | UNVERIFIED | no report found |
| T118 | Docs catch-up T95-T117 | review | #147 |

## Carried notes

- Open backlog notes: all files in `process/general-plans/backlog/` and each feature's `backlog/`; read `_GUIDE.md`.
- Envelope rule (from the 10-10-26 lapses): workers get "needs_input means STOP, do not merge, do not open a new PR". The planner measures cost per session and checks the 7 USD ask point.
- Known condition: `validate-backlog-notes` fails older notes (older schema).
- Linter and formatter: none configured (undone half of T13). Step C adds Ruff `F401` and `F841` and Knip in CI.

## Maintaining this file

At each planner session end: re-verify first (git log, file existence, GitHub); never copy numbers from context docs; update `Last verified`; one row per task; move superseded text to the archive, never delete it. Check the size with the PLANNER-BUDGET block in master-planner.md section 12.
