---
name: slice-1b-client-report
description: "Worker report for TTv2-1b, Timetable v2 Slice 1b: stopped at Step 0 (R1, R2 and R3 fail where the PLAN says stop); R4 to R6 pass or recorded, R7 baseline partly recorded"
date: 13-12-26
metadata:
  domain: pair-trading
  task: TTv2-1b
  branch: claude/timetable-v2-slice-1b
---

# TTv2-1b report: Timetable v2 Slice 1b, placement, gestures and the v2 client

## 1. Task ID

TTv2-1b, Timetable v2 Slice 1b (PLAN `slice-1b-client_PLAN_13-12-26.md`, envelope `slice-1b-client_REF_13-12-26.md`).

## 2. Outcome

**Partial, stopped at review in Step 0.** R1 and R2 (ledger order) and R3 (conditions lane source) fail. The PLAN says to stop and report on each of them, so steps 1 to 12 have not started and no source file has changed. Each failure has a cause and a proposed fix that does not reopen the slice's design. Both fixes need the owner's yes (heading 9).

## 3. Summary

- R1 and R2: v2 returns the same 21 event ids as v1's `agenda` on the E2E seed, in a different order. Two rules differ:
  - a delisting notice sorts at its scheduled date (frozen 4.3 `effective_at`), not its publication date;
  - events with the same start sort by id, not by row order.
- The ledger pages concatenate to the stub order (1 page of 21), so v2 agrees with itself.
- R3: `/conditions` without `tf` serves the `1h` interval. v1 embedded `build_conditions("1d", now)`. `/conditions?tf=1d` equals v1's `conditions_context` exactly, so `fetchConditions(null)` in D1b-1 should be `fetchConditions("1d")`.
- R4: the three FIL notices span 2.6 px at a 1,280 px plot over the E2E window (today ± 20 days), well inside 26 px. Pass, and the seed is unchanged.
- R5: Playwright's Chromium 153 registers `@property` `<length>`/`<number>`; the test transform computes to `matrix(1, 0, 0, 1, 205, 0)`, and a unitless `--x` is rejected (it falls back to `0px`). Pass.
- R6: callers recorded (heading 6).
- R7: vitest baseline recorded. The pytest and E2E baselines are still running in a separate worktree.

## 4. Files changed

This report only. No source, test or seed file is changed.

## 5. Commits

Branch `claude/timetable-v2-slice-1b`: one commit adding this report (SHA in the PR or branch log). No PR is open: there is no code to review yet.

## 6. Tests run

Step 0 ran in a throwaway pytest module (deleted). It seeded the full E2E stack in the order `seed_e2e_pair_trading.main` uses (universe, collection, screen, pair, supply, conditions, headlines, timeline, section), in an isolated cache with the Phase 07 fakes, and called the real app through `TestClient`. 13-12-26, about 15:40 to 15:50 UTC, at `3c429f0`.

| ID | Check | Result | Detail |
|---|---|---|---|
| R1 | v2 stub ids in stub order equal the manifest's `agenda` | **fail** | Same set (21 ids, none missing on either side), different order. v1 `agenda`: `filecoin:past, fil-v1, fil-v2, fil-d1, fil-l1, fil-l2, fil-l3, fil-v3, fil-v4, cedd04d4930c8257, 17f7db86af266412, 550e66fed08714ff, sui:sui-cliff, quant-network:qnt-cliff, filecoin:team-cliff, …`. v2 stubs: `filecoin:past, fil-v1, fil-v2, fil-l1, fil-l2, fil-l3, fil-v3, fil-v4, 17f7db86af266412, 550e66fed08714ff, cedd04d4930c8257, fil-d1, quant-network:qnt-cliff, sui:sui-cliff, filecoin:team-cliff, …` (the tail is equal). Causes: (a) `fil-d1` (delisting, published 2026-12-05 12:00, `scheduled_for` 2026-12-23 12:00): v1 sorts by `record.start` = publication; v2 by `effective_at` = `scheduled_for` (frozen 4.3; `timeline_index.py:602` `lexsort((rev_seq, id, start))`). (b) Equal starts: `cedd04…` (PEPE listing) and the two market-wide notices all at 2026-12-13 10:00, and the SUI and QNT cliffs on 2026-12-28. v1 breaks the tie by row order (`timeline.py:264`); v2 by id. The manifest's `agenda` is read from v1 `compose` (`pair_trading_seed/timeline.py:143`) |
| R2 | `/timeline/ledger?sort=date&dir=asc` pages concatenated equal `agenda` and the id count | **fail** (against `agenda`) | 1 page, 21 ids, `total` 21; the concatenation equals the v2 stub order exactly, so it fails for the R1 reason only |
| R3 | `/conditions` without `tf` equals v1's embedded `conditions_context` | **fail** | Without `tf` the server uses `anchors.DEFAULT_TF` (`1h`), so every figure, `tf` and `generated_at` differ. v1 calls `build_conditions("1d", now)` (`timeline.py:197`). Re-run with `/conditions?tf=1d`: **equal, no differing key** |
| R4 | The manifest's `cluster` ids fall in one 26 px span at the E2E width and window | pass | `fil-l1`..`fil-l3`, 1 h apart: 1.22 px at 600 px, 2.26 px at 1,112 px, 2.60 px at 1,280 px over the window `tl_from = today − 20 d`, `tl_to = today + 20 d`. Seed unchanged |
| R5 | Playwright Chromium honours `@property` with `<length>` and `<number>` | pass | HeadlessChrome 153.0.8010.12: `--x: 100px`, `--k: 2`, `--tx: 5px` give `matrix(1, 0, 0, 1, 205, 0)`; `--x: 100` (unitless) is rejected to the initial `0px`, so that mark's transform is `matrix(1, 0, 0, 1, 5, 0)` |
| R6 | Callers of the v1 `/timeline` response | recorded | api: `routers/pair_trading/timeline.py` (`_V1`, `_timeline_v1`, `response_model=TimelineResponse`); tests `no_verdict.py` (SECTION_MODELS, SEEDED_REQUESTS rows 99 to 100), `test_no_verdict_contract.py` (`_timeline_payload`, lines 249 to 285), `test_section_payload_no_verdict.py:161` (`"07": "TimelineResponse"`), `test_timeline_router.py` (v1 cases and the reference route at :144), `test_coin_list_states.py` (:33, :40, :138), `test_source_unavailable_values.py:23`, `test_universe_router.py:28` (path only). Not callers: `pair_trading_timeline_step_zero.py` and `test_timeline_step_zero.py` call `compose()` directly; `test_timeline_latency.py` and the seed call `compose()`. web: `TimelineSection.tsx`, `lib/api/pair-trading/timeline.ts`, `lib/types/pair-trading/timeline.ts`, `timeline/__tests__/{TimelineSection.test.tsx, fixtures.ts}`, and **`components/pair-trading/__tests__/ListMissing.test.tsx`** (renders `TimelineSection` with a v1 `TimelineResponse`; it is not in the PLAN's list). E2E: `pair-trading-timeline.spec.ts` reads only the manifest |
| R7 | Baseline counts at `3c429f0` (`main` `91eb1ed` plus docs) | partly recorded | vitest: 106 files, **1,047 passed** (15:37 to 15:40 UTC). `pytest api/tests/pair_trading` and `pnpm test:e2e` (with `COMPARISON_E2E=1`) are still running in the worktree `my_site-ttv2-1b-base`; their counts will be added here |

Also measured for the build to come: `getJson` (`web/lib/api/pair-trading/client.ts`) takes no `AbortSignal`, and step 1 needs one (`getTimeline(q, signal)`). The narrowest change is an optional `signal` parameter on `getJson`. That file is outside the PLAN's blast radius, so it will be a named deviation unless the owner prefers a copy inside `timeline.ts`.

## 7. Tests NOT run (and why)

Steps 1 to 12 and the exit gate: stopped at Step 0 (R1, R2, R3).

## 8. Deviations

None yet. Step 0 used one throwaway test module, now deleted; its outputs (the JSON of both responses, the ledger pages, `/conditions` and the `/evidence` golden for T1b-2) are kept outside the repo at `C:\Users\jamir\Documents\r7\step0\`.

## 9. Blockers

Two decisions for the owner. Each names the option I recommend.

**B-1, the ledger order (R1, R2).** The v2 order is the one the frozen spec defines: stubs "in the server's date order" (7.1) by `effective_at` (4.3), where a delisting's effective time is its scheduled date. v1's `agenda` sorts by publication time and breaks ties by row order.
- **Recommended:** the seed's manifest takes its `agenda` from the v2 stub order (`pair_trading_seed/timeline.py`, `_read_back`) instead of from `compose`. TT-16's ledger scenario keeps its assertion (`ids == agenda`), and R1 and R2 then hold by construction. This is a seed change of the kind R4 allows, but R1 does not allow it, so it needs a yes. Visible effect: on the page a delisting notice sits in the ledger at its scheduled date, and events with the same start order by id.
- Alternative: make v2 sort like v1. That needs `timeline_index.py` (forbidden in this slice) and contradicts frozen 4.3. Not recommended.

**B-2, the conditions source (R3).** D1b-1 says `fetchConditions(null)`, which serves the `1h` interval.
- **Recommended:** `fetchConditions("1d")`, which equals v1's embedded figures field for field on the seed (checked). That is a one-argument change to D1b-1, and the lane then shows exactly what it shows today.

With both answered I continue at Step 1. Nothing else in Step 0 blocks.

## 10. Follow-up

- Fill R7's pytest and E2E counts when the baseline run ends, and remove the worktree `my_site-ttv2-1b-base`.

## 11. Context cost

Read: the envelope, the PLAN, frozen spec sections 2.3, 3.10, 7.1, 9.1, 9.4, 10.3 to 10.6, 16 and the Slice 1b rows of 17, `pava_proto.py`, the timeline web components and tests, `lib/{types,api}/pair-trading/timeline.ts`, `client.ts`, `conditions.ts` (api client), the E2E timeline spec and `playwright.config.ts`, the v2 models and router, `pair_trading_seed/timeline.py`, `seed_e2e_pair_trading.py`, `comparison_e2e.py`, `test_timeline_latency.py` (seed fixture). On demand: none of the root context docs.
