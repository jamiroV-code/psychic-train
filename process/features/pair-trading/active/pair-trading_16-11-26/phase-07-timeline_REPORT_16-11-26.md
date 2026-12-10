---
name: report:pair-trading-phase-07-timeline
description: "Pair Trading Phase 07 phase report (UPDATE PROCESS 10-12-26, VERIFIED): Timeline view (research UI), per-leg evidence panel, governance votes from stored Snapshot items, gates, EVL with UI polish and mutation testing, live go-live"
date: 16-11-26
metadata:
  node_type: memory
  type: report
  feature: pair-trading
  phase: phase-07
---

# Phase 07 - Timeline and Leg Evidence: phase report (UPDATE PROCESS, 10-12-26)

Plan: `process/features/pair-trading/active/pair-trading_16-11-26/phase-07-timeline_PLAN_16-11-26.md`
Umbrella: `process/features/pair-trading/active/pair-trading_16-11-26/pair-trading-umbrella_PLAN_16-11-26.md`
Phase status: ✅ VERIFIED (all gates, independent EVL + review with UI polish and mutation testing, PR #279 merged; owner User Confirmation 2026-12-10, preview "works")

## 1 Task ID

pair-trading phase-07-timeline (inner loop step 7, UPDATE PROCESS). Branch `claude/pair-trading-p07-timeline`, worktree `C:/Users/jamir/Documents/my_site-pair-trading`, base `main` `96121ac8`. PR #279 head `59b9414c` (CI green), merged as `8d275deb` (CI on main green). This closeout: branch `claude/pair-trading-p07-closeout` from `main` `bf6ac2f6`.

## 2 Outcome

complete - EXECUTE (10 commits) done; independent EVL + review **PASS** at `59b9414c` with UI polish and mutation testing; PR #279 merged; live sync and owner-approved API restart done; owner preview "works" 2026-12-10. Phase 07 is ✅ VERIFIED.

## 3 Summary

- **Timeline view** `/pair-trading/timeline` (third and last view; research UI adopted in full, owner decision 2026-12-10, CR-P07-6): swim lanes incl. conditions as one lane, clustering, brush/minimap, presets, inspector drawer, date-ordered event ledger, the two legs always pinned with a stated reason, month-only dates as spans, coverage counts (AC-17).
- **Per-leg evidence panel** on `/pair-trading/pair`: next unlocks, tagged headlines, other supply evidence, narrative, each with source and date or a stated reason (AC-9).
- **Governance votes** read from the Phase 05b stored Snapshot items through the reviewed coin-to-space map (aave, uniswap, arbitrum; CR-P07-3); no Phase 07 collector, source row or budget row.
- Endpoints `GET /api/pair-trading/timeline`, `GET /api/pair-trading/evidence` (REF 10, 11.4).
- Owner preview 2026-12-10 on a data copy with real data: governance coverage ok for ARB, AAVE, UNI (REF 11.2 minimum of 3 coins met); UNI 1 vote in the window; HBAR 3 + ENA 4 unlock events; 5 of 72 coins shown.

## 4 Files changed

Phase 07 registry rows only (registry "Phase 07") plus own lines by transfer (router `__init__`, seeder runner, gate lists, `views.ts` + `SectionNav.tsx`, `pair/page.tsx`, `pair-trading-pair.spec.ts`, `web/playwright.config.ts` env + `testMatch`, `test_universe_router.py` R-1 line) and owner grants (`dataset_registry.py` `serves_sections`, one freshness guard line, `pair-trading.css` append). Deviations below.

## 5 Commits

- EXECUTE: `5f22c438`..`e27ba98f` (10 commits).
- EVL + review: PASS at `59b9414c`; fixes `2f618c12` (URL window outside the data span clamped or defaulted), `21f84ef3`, `7d4bc058` (mutation tests).
- PR #279 merged `8d275deb`. Preserving PR for the owner folder: #280 merged `bf6ac2f6`. This UPDATE PROCESS step: branch `claude/pair-trading-p07-closeout`.

## 6 Tests run

| Gate | Result | Verdict |
|---|---|---|
| pytest `api/tests/pair_trading` + `api/tests/tooling_guards` + `test_daily_gap_e2e.py` | 1732 passed / 1 skipped | PASS |
| vitest | 1037 passed | PASS |
| tsc, build:islands, next build | rc 0 | PASS |
| E2E (`COMPARISON_E2E=1` timeline, pair, screen, supply, headlines) | 53 passed | PASS |
| Mutation testing (EVL) | clustering, packing, gap segmentation, merge, labels, composer partition/counts, URL parsing; survivors killed by new tests | PASS |
| Full API suite | PR CI `api — pytest` | PASS |
| CI | PR head `59b9414c` green; main `8d275deb` green | PASS |

Live (2026-12-10): `sync-main` was blocked 07:58-14:17 ("not clean") by an untracked owner folder `process/general-plans/active/external-heartbeat_10-12-26/` in the live checkout. The folder was preserved byte-identical through PR #280 (merged `bf6ac2f6`) and then deleted from the live checkout by Main on the owner's explicit instruction. Sync 14:17 to `bf6ac2f6`; web rebuilt and serving 14:19; `mysite-api` restarted by Main with owner approval (backlog `api-restart-after-merge_NOTE_09-12-26.md`). Live `/api/pair-trading/timeline`, `/api/pair-trading/evidence` and page `/pair-trading/timeline` answered 200. Collector not restarted (Phase 07 changes no job).

## 7 Tests NOT run

- No re-run after this step: it edits process docs only.
- No full `pytest api/` run locally in this phase (CI ran it on the PR head).

## 8 Deviations

- **D-P07-1:** Screen E2E nav pins updated for the third view link.
- **D-P07-2:** SectionShell / PairView view-count pins updated (two -> three views).
- **Freshness guard line:** the single granted line tripped and used.
- **Info:** a Snapshot vote that moved is shown once, as first stored (no `prior` column; CR-P07-3).
- **Process:** two 429 rate-limit interruptions of agent sessions during the phase; models were never switched (Opus throughout).

## 9 Blockers

None for Phase 07. Known gaps:
- Untracked files in the live checkout block `sync-main` silently (no alert); new backlog note `live-checkout-untracked-blocks-sync_NOTE_10-12-26.md`.
- `mysite-api` still needs an owner-approved restart after an API-code merge (existing note `api-restart-after-merge_NOTE_09-12-26.md`).
- Unlock-schedule curation covers 21 of about 74 coins, so most Timeline rows read "no schedule source" (curation batches B03-B08).
- **Post-merge live defect, fixed (10-12-26):** on real data `/timeline` took 14.5-19.3 s and `/evidence` 14.4-16.0 s, past the web client's 10 s timeout, so the live Timeline view and the Pair evidence panel never loaded. Main's first live check only tested HTTP 200 with a 90 s curl timeout; EVL measured the seed only. Cause: `supply_archive.read_day` re-read every archive file per coin snapshot (1,397 calls). Fix PR #282 merged `5c971d66` (archive-day cache, LRU 64 days, read-only manifest views, sources/identity cached by file bytes, one DuckDB connection per `read_bars`; responses byte-identical; review PASS; flaky `LegEvidencePanel` test made to await the borrow row). Live after `mysite-api` restart: first `/timeline` 6.1 s, warm 1.6-2.4 s, `/evidence` 1.7-3.4 s; headless browser: Timeline visible after 2.8 s, Pair leg evidence after 0.8 s. Lesson recorded: live checks time the request and confirm the page renders, not just HTTP 200.

## 10 Follow-up

- Holder releases recorded in the registry (Phase 07 status line); the view list is closed at three.
- Next phase: Phase 09 - Integrated proof; RESEARCH + PLAN-SUPPLEMENT written 10-12-26 (phase-09 plan, last section).
- Baseline for the next phase: the EVL numbers above.

## 11 Context cost

Files loaded: Phase 08 report (format), Phase 07 plan (status, loop, handoff, EVL section), umbrella (status, handoff, state), registry (Phase 07 section), backlog listing. Approximate tokens: unmeasured (about 30k).

---

## Closeout Packet (phase program shape)

1. Selected phase plan path: `process/features/pair-trading/active/pair-trading_16-11-26/phase-07-timeline_PLAN_16-11-26.md`
2. Phase status: ✅ VERIFIED (owner preview "works" 2026-12-10).
3. What green proves: timeline composition, partition and coverage counts; evidence categories with stated reasons; governance vote events from stored Snapshot items via the reviewed map; no-verdict over the new models and rendered copy; UI layout rules under mutation; real governance minimum met on the owner's data copy. It does not prove schedule coverage beyond the 21 curated coins.
4. Regression status: earlier-phase tests changed only by D-P07-1, D-P07-2 and the granted guard line; CI green on PR head and main.
5. What remains outside this phase: the two process gaps above, curation B03-B08, Phase 09.
