---
name: master-plan-archived-rows-22-12-26
description: "Verbatim MASTER-PLAN.md as it stood on main 87df5dd6, moved 22-12-26 when the board was shortened to its 19,000-byte limit. Holds the full evidence cells of every row. History only."
date: 22-12-26
---

# Archived MASTER-PLAN.md (main `87df5dd6`, 22-12-26)

Everything below the line is the old file without its front matter, word for word: the full 13-column rows whose short form is on the board now.

---

# my_site — Master Plan (board and task registry)

**Last verified:** 2026-12-19 ~15:20 UTC against GitHub, `origin/main` `d0a125e0` (PR #317 merge); open PR #316. Source: owner handover `process/handover_18-12-26/HANDOVER_18-12-26.md` (branch `claude/project-thread-tz4t6a`). Rows P16-P19 added from that handover; older rows keep their earlier verification (2026-12-07 for P12-P13, 2026-10-30 / 2026-11-06 for rows before P12).

**This file is the one board.** Each task has one row here; details live in its task folder. Revisions 1-6: `process/archive/master-plan-revisions_02-10-26.md`. Protocol: `process/development-protocols/master-planner.md`. Direction: north-star.md. State: current-state.md.

## Rules in one screen

- **Writer:** only the Master Planner session edits this file. Workers request updates in report headings 9 and 10.
- **Status vocabulary:** `proposed, approved, queued, in_progress, review, accepted, archived` plus `blocked, failed, cancelled, needs_input`. A status stronger than `review` needs independent evidence (an independent review report, CI on the merge SHA read with `gh`, vc-tester, or the owner); a merge alone is `review`. `UNVERIFIED` = not re-checked.
- **IDs:** `T#` historical tasks, `R#` recovery program, `P#` programs and product tasks. `Prio` is H / M / L. Test tiers are written RT0-RT4 (operating-instructions.md).
- **Lanes:** max 3 concurrent worker sessions, excluding the Master Planner. Owned globs never overlap; shared files have one owner at a time.
- **`approved`** = standing EXECUTE consent for that task only.

## Active lanes

At 19-12-26 (owner rules: j merges every PR; agents never push `main`; "ready to merge" = full api + web suites on the exact head and all 3 CI checks green):

- **Pair Trading (P16):** Bundle D = PR #317 merged 19-12-26 (merge `d0a125e0`); every acceptance row of both specs is built. Left: the small follow-ups in row P16 (incl. the E2E seed-clock fix for `section:390` / `timeline:68`), `mysite-api` restart after PC sync, UPDATE PROCESS and archive with j's go.
- **Narrative (P17):** P5 = PR #316 (`claude/narrative-p5`, head `40f22d19`, non-draft). Final brief. Waits on the builder's fixes for review `pr316-review_18-12-26.md` (B-1, S-1, S-2), the planner recheck, then j's merge. Deadline: before the first Sunday calibration run, 20-12-26.
- **Quant specs (P18):** spec-only, 11 branches in sync at `9116bcdb`. Waits on j's governance approvals D-39..D-42 and D-45.
- **Ops (P19):** watch-api grace period (unbriefed), process-docs catch-up (this update), branch cleanup with j's go.
- Old collector slices (W8c2 fix round 3 #198, W8d3, W8e #192) are done and historical; no open lane.

## Registry

Columns: ID · Objective · Prio · Status · Parent · Deps · Worker/session · Branch/worktree · Scope + acceptance · Test req/budget · Report + commit refs · Blockers/risks · Outcome / archive location. A dash means none or not applicable.

### Historical tasks (reconciled from revision 6)

| ID | Objective | Prio | Status | Parent | Deps | Worker/session | Branch/worktree | Scope + acceptance | Test req/budget | Report + commit refs | Blockers/risks | Outcome / archive location |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| T1, T1b, T13 | pytrends partial-hour fix (PR #6/#7/#8) and CI workflow | H / M | accepted | - | - | - | merged | done | - | verbatim rows: `process/archive/master-plan-archived-rows_10-10-26.md` | - | on main |
| T3 | narrative-v2 (PR #7) | H | review | — | T1b | — | merged | RFC-1..6 VERIFIED, RFC-7 CODE DONE | user walkthrough | PR #7 | AC-14 walkthrough outstanding | `narrative-mindshare/active/narrative-v2_25-09-26/` |
| T4 | Reddit secrets, or drop Reddit | M | needs_input | — | — | user | — | add secrets or drop the source | — | rev 6 | user: leave for now | — |
| T5 | `/pairs` automation | M | review | — | — | — | merged | nightly refresh then compute | CI | PR #11 | CODE DONE not VERIFIED; commit inert on Actions | — |
| T7 | narrative-dashboard v1 closeout | M | needs_input | — | T3 | user PC | — | 2 PENDING review decisions; AC-3/AC-12 | user PC | two PENDING decisions | user PC only | `narrative-mindshare/active/narrative-dashboard_24-09-26/` |
| T8-T10, T17, T24, T25 | superseded, cancelled or done housekeeping | L | cancelled / superseded / accepted | - | - | - | - | see archive | - | - | - | verbatim rows: `process/archive/master-plan-archived-rows_10-10-26.md` |
| T11 | lying plan status strips | L | review | — | R13 | — | this branch | fixed strips in two plans | RT0 | R13 `448b10c` | PR #5 fix UNVERIFIED on main | — |
| T12 | equity provider decision | M | proposed -> superseded in part | — | R13 | — | — | LSE ADOPT-WITH-LIMITS, private use | — | `completed/lse-data-verification_17-09-26/VERDICT.md` | page is P6 | P6 |
| T14 | UI shell | M | review | P3 | — | — | merged | Direction D shell | user visual acceptance | PR #9 | no visual acceptance recorded | `active/ui-shell_28-09-26/` |
| T15 | adapter provider-term flags | L | proposed | — | — | — | — | demoted 02-10-26 (personal use) | — | RECOVERY Q7 | — | — |
| T16, T18-T20, PERF, T29-T31 | root README, dead helpers, stale-plan archive, tsbuildinfo, perf baselines and three small fixes | L | archived | - | - | workers | merged | all done | RT0-RT3 | PRs #14, #23, #22, #15, #24, #26, #28, #30; vc-tester PASS each | - | verbatim rows: `process/archive/master-plan-archived-rows_10-10-26.md` |
| T21 | `cache.py` refactor | L | proposed | — | everything merged | — | solo | six near-identical path/read/write triplets | RT3 | — | low value vs personal-use goal | — |
| T22 | cache-isolation trap in tests | L | proposed | — | — | — | — | not a live bug | — | rev 6 | — | — |
| T23 | reconcile branches | M | in_progress | — | — | Master Planner | — | seven branches deleted by user 03-10-26 | — | RECOVERY section 7 | 3 left | — |
| T26 | pytrends 0.0 questions (`layer 2 crypto`, `l2s`, `pytrends-blended/rwa`); confirm RFC-1 gating marks them `insufficient` | M | needs_input | — | T3 | — | — | open finding | — | rev 6 | data quality | — |
| T27 | snapshot cron timing: all five crons at 11:17-13:17 UTC plus a midnight-crossing warning | M | review | P1 | — | — | merged | crons fire before UTC midnight | `gh run list` | PR #11 | start times unchecked | — |
| T28 | non-atomic parquet writes | H | review | P1 | — | — | merged | `cache.py` temp-then-rename | full pytest (P1 EVL) | PR #11 `ba82986` | `etf_flows` write non-atomic (backlog) | — |
| T32-T40, T42-T44 | screener batches 1-4 and zoom fix | H / M | review (T39, T44 accepted) | P4 | - | workers | merged | per SPEC | per SPEC | batches 1-4 merged, `bfb7793` | PC probes pending | verbatim row: `process/archive/master-plan-archived-rows_21-10-26.md` |
| T49 | S9F LSE adapter live-shape fix (added outside the plan after the user's probe) | H | review | P6 | T48 | `session_01BJ52mKHgXHYs8DPELeHpdc` | `claude/t49-lse-live-shape` (merged) | S9F | RT3 | PR #58 `2223e95`; CI + planner diff read only, no tester (user's decision, near usage limit); 1.01 USD | no live call run by an agent | same |
| T50 | S9E market-hours refresh worker + equities freshness strip | H | review | P6 | T49 | `session_01YHqbhmpwYL18wnvzvSFDta` | `claude/t50-s9e-equities-refresh` (merged) | S9E | RT3 | PR #59 `7de6dea`; tester PASS (pytest 1127/1/5, vitest 476 in 59, e2e 92 in 11); 3.59 USD | AC-S9E-1 CONDITIONAL: 30/60 min constants unmeasured (P-S9-2) | same |
| T51 | equities catch-up fix after downtime (fast lane) | M | review | P6 | T50 | one execute agent in the planner session | `claude/t51-equities-catchup-fix` (merged) | worker `_behind` rule | RT3 | PR #60 `bfb7793`; pytest 1134/1/5 (worker); CI + planner diff read only, no tester (user's decision); cost not metered | none | same, report `-t51_REPORT_13-10-26.md` |
| T2, T6 | not present in any revision | — | n/a | — | — | — | — | numbering gaps, recorded as unknown, not invented | — | — | — | — |

### Programs and product tasks

| ID | Objective | Prio | Status | Parent | Deps | Worker/session | Branch/worktree | Scope + acceptance | Test req/budget | Report + commit refs | Blockers/risks | Outcome / archive location |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| P1 | pipeline completeness | M | review | — | — | — | merged | scheduled refresh jobs, atomic writes, cron timing | CI | PR #11; closeout in `pipeline-completeness_28-09-26/` | cron firing unverified; inert commits | `active/pipeline-completeness_28-09-26/` |
| P2 | deployability (home PC + Tailscale) | M | review | — | — | — | merged | `deploy/` launchers, CORS, runbook | user PC | PR #10 | verifiable on user PC only | `active/deployability_28-09-26/` |
| P2b | stale-build guard | M | superseded by R12 | P2 | — | — | — | gap from the 2026-10-01 live incident | — | — | — | R12 |
| P3 | UI Direction D | M | review | — | — | — | merged | same as T14 | user visual acceptance | PR #9 | — | `active/ui-shell_28-09-26/` |
| P4 | realignment: delete verdict code, screener groups, 30-coin cap, spaghetti, BTC leg strip, 15-min refresh | H | in_progress | - | - | - | - | 19 ACs | per SPEC | `active/personal-tracker-realignment_02-10-26/` | batches 1-5 merged (T32-T51), S10 optional and not started; PC probes pending; worker spend 86.13 of 100 USD at 13-10-26 | verbatim row: `process/archive/master-plan-archived-rows_21-10-26.md` |
| P5 | narrative baskets: My baskets, attention score vs top-100 reference, Discovery tab, daily refresh; verdict/momentum code deleted | H | merged | - | P4 | - | `claude/t68..t86-*` | 12 active ACs | RT0-RT3 | `active/narrative-baskets_02-10-26/`; merged 16-17 Oct (T68-T86, T87 BNB, T88 #124, T89 #125, T90 #126, T91 #128, T92 report #127, T93 #129) | owner live probes; X key and caps in private env | D-17..D-20; verbatim row: `process/archive/master-plan-archived-rows_21-10-26.md` |
| P6 | LSE equities page with Add button, private-use note | M | review | - | P4 | - | - | realignment SPEC | per SPEC | REALIGN SPEC | built: T45-T51, accepted with known gaps (PRs #54-#60); open: P-S9-2 (on-PC page, real-close timing), P-S9-3 (phone/iPad); gaps: `equities-known-gaps_NOTE_13-10-26.md` | `active/screener-batch5-equities_12-10-26/` (not archived, needs the user's go) |
| P7 | protect pytrends partial-hour fix and nightly archive (guard tests) | M | proposed | P4 | — | — | — | BASKETS Decision 16, AC-25 | RT2 | BASKETS SPEC | — | — |
| P8 | Human-confirmed market framework | M | proposed, PAUSED by owner 14-10-26 | - | - | - | - | owner must decide which input fits which timeframe before resume | per SPEC | SPEC `active/market-framework_13-10-26/`; PR #63 | paused; its proposed exception text (labelled D-15 in the SPEC) is renumbered on resume | `active/market-framework_13-10-26/` |
| P9 | Data integration tooling: REA wrapper + Scrapling tiers 1-3, `tools/data-integration` | M | approved (owner 14-10-26) | - | - | workers | `claude/t53..t67-*` | PLAN PASS; programme built, merged 13-16 Oct (T53-T67, PRs #66-#95), D-15, D-16 | RT0-RT3; worker spend 97.66 USD | plan `active/data-integration-tooling_13-10-26/` | BTC-HIST open; owner probes AC-16/17/20 pending; tiers 2/3 not proven live; P8 stays PAUSED | verbatim row: `process/archive/master-plan-archived-rows_21-10-26.md` |
| P10 | weighted attention signal and tradeable universe | H | in_progress | P5 | - | workers per slice | `claude/t96..t118-*` | weighted scoring W1-W3, W9 done, weights v2 (#156); universe U1 #145, U2 #146, U3 #151, U4 #144, U6 #160 merged; U5 UNVERIFIED. Proposed, not approved: W4 detail table, W5 github_dev, W6 defillama, W7 exchange_activity (Coinbase, Kraken). Trends T100a, T100b, T100c and W8a-W8d2, W8c2, W8e, W8e2, W8f, W8g merged (fix round W8c2 in open #198), see board-2 | RT0-RT3; ceiling 200 USD | SPECs and PLAN in `active/narrative-baskets_02-10-26/` (`weighted-signal_SPEC`, `universe-narratives_SPEC`, `universe-narratives_PLAN`); rows T95-T118 below, T119-T221 and W8c2-W8g in `process/MASTER-PLAN-board-2_29-10-26.md` | G-OWN review of the 11-narrative list passed by the owner 21-10-26 (planner-reported), merged as #148; Reddit and X access or enablement status UNVERIFIED (W8c #185 and W8d2 #186 code merged); weights are the owner's call (D-24); exchange tokens are IN as a narrative (D-27, #160); scheduled checks `trig_01L2U9sNDtrJ59DCjvXYdBVG` (2027-01-18 calibration) and `trig_015hASBMDARhqyxofVKv3Ghd` (2027-04-18 suggestions); T96-T107 skipped PLAN/VALIDATE/EVL (D-26) | D-22..D-28 |
| P11 | BTC daily momentum signals: API calculation plus BUY/SELL markers on the existing BTC legs chart | H | review | — | T222 → T223 | workers in order | `claude/t222-btc-momentum-api` → `claude/t223-btc-momentum-chart` (merged) | RFC-001: BTC daily visual events only; no trades, orders, or allocation | RT4; API suite for T222, final gates after T223 plus independent tester; 2 fix cycles/gate | Plan `active/btc-momentum-signals_02-11-26/`; PRs #241 (T222), #242 (Windows repair, T224), #243 (T223), merged 06-11-26; reports `T222_API_REPORT_03-11-26.md`, `T223_CHART_REPORT_06-11-26.md`; decision D-32 | Open: owner on-screen check of the chart (agent screenshots only); external-consumer inventory for the additive `signals` field before deploy; 3 unrelated E2E failures (D18-mode spec, two /narrative 375px specs, backlog note on branch `claude/backlog-narrative-375-overflow`) | `active/btc-momentum-signals_02-11-26/` (left in place; archive needs the owner's go) |
| P12 | Data Freshness, Self-Healing & Single-Checkout Consolidation (`RFC-000`–`RFC-005`, incl. Pair Trading Option 1 `RFC-003b`) | H | archived | — | — | planner + execute + `vc-tester` | `claude/freshness-unified` (synced w/ `origin/main` `#253` at `afb0cba0`; PR pending push/review) | `AC1`–`AC20` in `data-freshness-self-healing_SPEC_04-12-26.md`: `FreshnessSupervisor` + WAL store, creator-pause cascade, `observe_only` Pair Trading bridge, DPAPI Telegram + watchdog, all 11 pages + `/system`, CI guards, single-checkout `SCREENER_DATA_ROOT` cutover | RT4 + 5-artifact `vc-risk-evidence-pack` + live `Agent-Probe` | `completed/data-freshness-self-healing_04-12-26/`; commits `faaed590`, `5dfc9bde`, `d30ab70d`, `cd80ac66`, `5e9b7eeb`, `741624f6`, `a3da3d87`, `dd4be554`; Gate 1 `167/167`, Vitest `909/909`, E2E `124/124` (incl. 1x isolated rerun), DPAPI `telegram.dat` live (`PID 2196`) | Residuals: multi-week sleep/wake soak, first live 08:00 Brussels digest, physical-phone Tailscale walkthrough, PR push/CI/merge to `main`; 9 pre-existing pytest failures + 1 Windows `bash` PATH test outside scope | `process/general-plans/completed/data-freshness-self-healing_04-12-26/` |
| P13 | `/onchain` Quant Workbench & Chart Redesign (`RFC-001`–`RFC-005`) | H | accepted / archived | — | — | planner + execute + `vc-tester` + code review | `claude/onchain-quant-workbench` (branched from `main` `e3bb7148`; PR push/merge pending) | `AC-1`–`AC-15` in `onchain-quant-workbench_SPEC_07-12-26.md`: Python spike bounds + rolling 180d Z-score (`180d Std-Dev (σ)`), `All\|Core\|Late-start` + `Solo`, sparse log ticks, hover spotlight + right-rail labels, `EMA7`+`EMA28` default + `Raw`/`Log`, `▲` ceiling markers, linked crosshairs + independent zoom, shared provenance, 2-col CSS `subgrid`, `onchain.spec.ts` wired into `playwright.config.ts` | RT4 + `vc-tester` EVL + read-only real-cache `AC-15` probe | `completed/onchain-quant-workbench_07-12-26/`; commits `6cc0cd01`, `85695342`; EVL (`6cc0cd01`): pytest `79/79`, `build:islands` `1099`, `tsc` `0`, Vitest `924/924`, E2E `54/54` + `AC-15`; post-fix (`85695342`): `build:islands` `1099`, `tsc` `0`, E2E `51/51`, live `:3000/onchain` `HTTP 200` | Residuals (`WITH_GAPS`): full `tooling_guards/` & repo-wide `pytest api/` not run on Windows (`bash` PATH gap); `new_addresses` & `solana`/`bnb`/`tron` out-of-scope placeholders; PR push/CI/merge to `main` pending | `process/features/onchain-activity/completed/onchain-quant-workbench_07-12-26/` |
| P14 | LLM narrative onboarding + PC-only data collection | H | done / archived | — | — | planner + execute | PRs #255, #256, #257, #258, #259, #261 | Workers AI drafts, V1–V15 validation, Telegram approval bot, mode `live`; data jobs off GitHub | probe report PR-1–PR-9 | `narrative-mindshare/completed/llm-narrative-onboarding_07-12-26/` | sync-main first run unobserved; `test_browser_cdp` flaky | shipped; D-36–D-38 |
| P15 | Pair Trading research workspace (Phases 01-09: identity, collection, Screen, Pair, headlines, supply, Timeline, conditions, integrated proof) | H | done (all phases ✅ VERIFIED; Phase 09 owner confirmed 2026-12-12) | — | — | planner + execute + `vc-tester` | `claude/pair-trading-p09-closeout` (close-out docs) | AC-1..AC-20 in the program SPEC; roll-up in `phase-09-integrated-proof_REPORT_16-11-26.md` | RT4 + owner-PC runbook R1-R9 + AC-11 real sample | PRs #283-#288; Phase 09 report | accepted gaps listed in the Phase 09 report; F-9-2 slow cold requests | `pair-trading/active/pair-trading_16-11-26/` (archive pending); next program: Pair Trading UI upgrade, now P16 |
| P16 | Pair Trading section UI upgrade + Timetable v2 (PT-UI-1..2c1, Timetable Slices 2-7, Bundles B-D, data tracks) | H | review (all bundles merged; follow-ups open) | P15 | - | PT planner thread + PT builder (j's PC) | `claude/bundle-d` (PR #317, merged `d0a125e0` 19-12-26) | every acceptance row of both specs is built; owner accepted D-D-1..6 18-12-26 | full api + web suites on exact head + 3 CI checks; E2E in cloud ~13 min | merged: #295, #296, #298, #299, #302, #305, #307, #309, #313, #315 (merge `60bdd4b`), Bundle D #317 (merge `d0a125e0`, report `bundle-D_REPORT_18-12-26.md`) | 3 perf budgets missed (causes outside bundle); E2E seed-clock drift fails `section:390` and `timeline:68` at some times of day, also on main (PP-6; fix = fixed clock in the seed). Follow-ups: both-legs double ring, `sources.status_rows` cache, vectorised USD tail, fingerprint cache (owner decision), lanes re-measure, E2E hydration wait. Owner checks: D-9 ChartStatus Brussels time, Slice 2 Step 13 L1/L1b render, `share-above-average` cold read; 14 B03 placeholder rows; CRO vote. Handoff: PT-UI-4 "Pair page applies tl_asof", no second `tl_asof` writer | `pair-trading/active/pair-trading-ui-upgrade_12-12-26/` (SPEC rev 2.3), `pair-trading/active/pair-trading-timetable-v2_10-12-26/` (SPEC rev 2.1 frozen); UPDATE PROCESS + archive with j's go |
| P17 | Narrative zero-cost pipeline P0-P5 | H | review (P5 open) | P10 | - | narrative planner thread + narrative builder (j's PC) | `claude/narrative-p5` (PR #316, head `40f22d19`) | program complete in code once P5 merges | full api + web suites on exact head + 3 CI checks | merged: P0 #297, P1a #300, P1b #303 (+ #306), P1c #310, P1c terms #311, P2 #312, P3+P4 #314 (merge `2133073f`); open: P5 #316. Perp OI full-year backfill finished 18-12 (66 coins, 4,091 days, exit 0) | #316 not mergeable yet: B-1 (24 calibration cells score the same, would inflate M), S-1 (half-written trial-register line), S-2 (Telegram quiet-hours note never sent); builder starts from `40f22d19`. Merge before Sun 20-12-26. Carry: D5-11 single gate path; runner-wiring bug class; CRLF. Owner steps after merge: initial YouTube/Farcaster list cards, stream keys, toggles file without BOM, DataRoot on PC scripts, `narrative.spec.ts` on PC, first calibration read after 18-01-27, later v3->v4 switch PR | `narrative-mindshare/active/narrative-zero-cost-pipeline_08-12-26/` |
| P18 | Quant platform upgrade (Steps 1-12, momentum factor, Linux server ops) | M | proposed (spec-only) | - | P16, P17 for Steps 3-4 | quant spec thread | 11 `claude/quant-*` / `ops-linux-laptop-server-spec` / `momentum-factor-spec` branches, all at `process/research/specs` `9116bcdb` | specs only, no code; builder briefs only when j asks | - | approved: D-44 (14-12), D-46 Step 8A (18-12), D-47 Step 12 (19-12); none in `decisions.md` yet (recorded with each first build PR). Step 12 spec r1.1, Step 8A spec r1.3 | **pending j: D-39..D-42** (`governance-d39-d42-draft.md`; D-39 before Step 1 PLAN) and **D-45** (external dead-man's-switch heartbeat). To do: narrative-sync recheck of Steps 1, 2, 5, 7, 8, 9 (due after #316); class-2 tag recheck (due now, #317 merged); Steps 3-4 spec after P16/P17. Sync rule: change all 11 branches together. Budget cap 5 USD/month | `process/research/specs/` on the spec branches (start: `quant-upgrade-handover_14-12-26.md`) |
| P19 | Ops follow-ups from the 18-12 handover | L | proposed | - | - | unassigned | - | watch-api grace period (`deploy/watch-api.ps1` restarts api during its ~3 min startup); MASTER-PLAN/current-state catch-up (done in this update); confirm P10 scheduled checks still exist; delete old `claude/*` branches with j's go | per task | draft `process/handover_18-12-26/project-files/ops_16-12-26/watch-api-grace_DRAFT_16-12-26.md` (handover branch) | not briefed | - |

### Weighted signal and universe tasks (T88-T118, compact rows)

Columns: ID · What · Status · PR / evidence · Cost. The 21-10-26 rows with their cost figures are verbatim in `process/archive/master-plan-archived-rows_29-10-26.md` (planner-measured costs are there; none is repeated or extended here). `review` = merged, not independently reviewed or EVL-gated. Report-only tasks have no PR. Tasks T119-T221 and W8c2-W8g: see `process/MASTER-PLAN-board-2_29-10-26.md`.

| ID | What | Status | PR / evidence | Cost |
|---|---|---|---|---|
| T88, T89, T93 | P5 refresh fix, verifier fix, extra hardening | review | #124, #125, #129 | see archive |
| T95, T97, T109, T116 | report-only: discovery data check, sources audit, reviews | review | report only | see archive |
| T96, T98, T99, T101, T102 | discovery lag fix, weighted-signal SPEC, wiki articles, W1 scoring, Wikipedia title checker | review | #131, #132, #133, #134, #135 | see archive |
| T103, T104, T105, T106, T107 | W2 history endpoint, W3 chart, W9 frozen snapshots, Discovery table, chart panels | review | #136, #138, #137, #140, #139 | see archive |
| T108, T111, T112 | universe-narratives SPEC, PLAN, VALIDATE (`Gate: PASS`) | review | #141, #142, #143 | see archive |
| T110 | small fixes on #140 | review | commit `d434621` inside #140 | see archive |
| T113 | U1 narratives file and loader | review | #145 (part merged before review), merged 2026-10-21 | see archive |
| T114 | U4 symbol source; owner probe P-CG passed 21-10-26 (planner-reported, see archive) | review | #144 (part merged before review), merged 2026-10-21 | see archive |
| T115 | U2 reasoned exclusions, label-only volume | review | #146, merged 2026-10-21, merge `911a703` | 3.75 (21-10-26 row) |
| T117 | independent review of T115 | UNVERIFIED | no report file found in the repo at 29-10-26; whether it ran is not recorded | unmeasured |
| T118 | docs catch-up T95-T117 | review | #147, merged 2026-10-21, merge `b616e45` | unmeasured |
| T100 | Trends backfill (original proposal); T100a, T100b, T100c merged, see board-2 | proposed | not approved as a single task | - |

Worker spend: about 188 of the 200 USD ceiling at 21-10-26 (planner figures); spend after 21-10-26 is UNVERIFIED.

### Recovery program (master-planner-recovery)

| ID | Objective | Prio | Status | Parent | Deps | Worker/session | Branch/worktree | Scope + acceptance | Test req/budget | Report + commit refs | Blockers/risks | Outcome / archive location |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| R4 | master-planner.md protocol + templates | H | review | — | — | Gate 2 execute | same | F7, F11 | RT0, C7, C12 | `b78e652`; green | branch-delete unverified | `process/development-protocols/master-planner.md` |
| R8 | test policy into all-tests.md | M | review | — | R6 | Gate 4 execute + independent vc-tester | same | F12, planner budget pin | RT0, G4-1..G4-11 | `753db23`; green | needs user's Gate 4 acceptance | operating-instructions.md, all-tests.md |
| R9 | housekeeping (approved items only) | L | proposed | — | — | — | — | H1-H10 per approval | validators | — | user 03-10-26: H2 = T20, H8 = T16, H1 declined (T17), rest deferred | backlog `gate5-deferred-candidates_NOTE_03-10-26.md` |
| R10 | deploy path doc + stale-build guard proposal | M | proposed | — | — | — | — | RECOVERY section 8 | RT0 | — | — | Gate 5 |
| R11 | archive index + session triage | L | proposed | — | — | — | — | grow `process/archive/index.md` | RT0 | — | — | Gate 5 |
| R12 | deploy fixes: kill-by-port before build, stale-build guard in `start-web`, post-start smoke check | M | accepted | P2 | - | workers W1-W4 | `claude/r12-deploy-fixes` (merged) | owns `deploy/*.ps1`; user PC record 10-10-26 | RT4 | PR #45 `86ddebc` (code), PR #48 `a2fd4b5` (record); review-decision approved-with-concerns; W1 2.45 + W2 4.56 + W3 1.39 + W4 0.77 USD | ACCEPTED WITH KNOWN GAPS (W1-W4): HTTP non-200 and build-id-mismatch smoke branches shape-tested only; exit 6 seen only for process-exited; failed-smoke port stop could exit 5 first; invalid WebPort under -ReportOnly exits 2. W4 self-merged PR #48 despite NEVER merge | `active/r12-deploy-fixes_03-10-26/` (left in place; archive needs the user's go) |

## Carried notes

- Open backlog notes: all files in `process/general-plans/backlog/` (`<name>_NOTE_<dd-mm-yy>.md`; read `_GUIDE.md`). Closed: `lse-live-shape-verification` (12-10-26). New 13-10-26: `equities-known-gaps`, `lse-api-key-deploy-handling`.
- Envelope rule (from the 10-10-26 lapses, `process/archive/index.md`): workers get "needs_input means STOP, do not merge, do not open a new PR; cost is reported by the planner, not the worker"; the planner measures cost per session from the session record at report time and checks the 7 USD ask point (T41 passed it unrecorded).
- Known condition: `validate-backlog-notes` fails 45 notes (older schema).
- Linter/formatter: none configured (undone half of T13, not a task).

## Maintaining this file

At each planner session end: re-verify first (git log, file existence, `gh pr view`); never copy numbers from context docs; update `Last verified` and the base SHA; one row per task; move superseded narrative to the archive, never delete it.
