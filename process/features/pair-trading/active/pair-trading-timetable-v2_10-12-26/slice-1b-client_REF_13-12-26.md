ROLE: WORKER
You are a WORKER: direct lane. Do not orchestrate, do not spawn sessions or subagent chains, load only the files listed below; this overrides any orchestrator wording in CLAUDE.md or elsewhere. omp does not show you CLAUDE.md, so the hard rules are written here.

Task: TTv2-1b - Timetable v2 Slice 1b: the Timeline page on the v2 read model, with PAVA mark placement, culling, the two-phase gesture pipeline, the shared crosshair and readout strip, tiled detail loading; v1 leaves the `/timeline` route (PLAN steps 0 to 12).
Acceptance: TT-7 to TT-16 and TT-68 (frozen spec section 17, Slice 1b rows) and T1b-1 to T1b-12 (PLAN) green; Phase 07 E2E scenarios unchanged; every existing gate green or within the R7 baseline; one draft PR open; report written.
Approval: this envelope is the owner's ENTER EXECUTE MODE for Slice 1b (PLAN PVL: done 13-12-26).

Branch: `claude/timetable-v2-slice-1b` on origin. It is `main` at `91eb1ed` plus one commit holding the PLAN, this envelope and the PAVA prototype. Check it out; do not branch from `main` again.
Where: an omp isolated checkout or a new git worktree. Never the live checkout `C:\Users\jamir\Documents\my_site`, never `C:\Users\jamir\Documents\my_site-pair-trading` or `my_site-narrative-onboarding-a` (other work), never write under `C:\Users\jamir\AppData\Local\my_site\data\cache`. An isolated checkout may start with no remote: add `origin` = `https://github.com/jamiroV-code/psychic-train.git`, fetch, push only your branch; `gh` needs `-R jamiroV-code/psychic-train`. Publish from your checkout only.

Read, in this order (F = `process/features/pair-trading/active/pair-trading-timetable-v2_10-12-26/`):
1. `F/slice-1b-client_PLAN_13-12-26.md`: decisions D1b-1 to D1b-8, blast radius, Step 0 checks, steps, criteria, exit gate.
2. `F/pair-trading-timetable-v2_SPEC_10-12-26.md` (frozen), only sections 2.3 (DF rows), 3.10, 7.1, 9.1, 9.4, 10.3 to 10.6, 16 and 17 (Slice 1b rows). Normative.
3. `F/references/prototypes/pava_proto.py`: the placement to port, with its test cases.
4. The code you change: `web/components/pair-trading/timeline/*`, `web/lib/{types,api}/pair-trading/timeline.ts`, `web/e2e/pair-trading-timeline.spec.ts`, `api/routers/pair_trading/timeline.py`, `api/models/pair_trading/timeline.py` (read only).
Only if needed: `F/pair-trading-timetable-v2_slice-1a_SPEC_12-12-26.md` section 4 (the v2 wire), `process/context/operating-instructions.md`, `process/context/tests/all-tests.md`.

Owned files: the PLAN's blast radius (New, Changed web, Changed api from R6); `F/slice-1b-client_REPORT_<dd-mm-yy>.md`; the PLAN's phase-loop and evidence rows.
Forbidden: `web/components/pair-trading/evidence/LegEvidencePanel.tsx`; `web/app/pair-trading/pair/page.tsx`; `selection.ts`; `globals.css`; `web/package.json` and `web/pnpm-lock.yaml`; `api/pyproject.toml` and `api/uv.lock`; `api/analytics/pair_trading/timeline.py` (`compose`, kept for `/evidence`); `timeline_{index,select,wire,supply}.py`; `/evidence`; collectors, jobs, store write paths, `sources.json`; the islands; both specs; `CLAUDE.md`; `AGENTS.md`; `.github/**`; `process/context/**`; `main`.

How to work: Step 0 first and record R1 to R7 in the report; a failing R-check stops you where its row says so. Then steps 1 to 11 in order, TDD: write the step's failing tests, make them pass, run them plus `pnpm --filter web test` and `pnpm --filter web exec tsc --noEmit` (and `api/tests/pair_trading` from step 10 on), then one commit per step. Step 12 (timed check on the owner's data copy) is yours only if ports 8150 and 3150 are free: API with `SCREENER_CACHE_ROOT` = `C:\Users\jamir\Documents\step0-copy\cache`, `SCREENER_REFRESH_WORKER=0`, `PAIR_TRADING_COLLECTOR=0`; otherwise record it as not run.

Settled points (do not reopen):
- The eight PLAN decisions D1b-1 to D1b-8 stand: conditions lane from `/conditions`; ledger from `/timeline/ledger` pages of 100 plus `/timeline/events`; names say "revised" without the change text; `TimelineSwimlanesSvg` becomes an adapter and `LegEvidencePanel.tsx` keeps an empty diff; `/timeline` serves only v2 and the `v` parameter goes, `compose()` stays; one generic tile loader whose 1b resource is detail prefetch; readout strip without L1 parts; counts do not narrow on a toggle.
- `useCrosshair.ts` and `ReadoutStrip.tsx` live in `web/components/pair-trading/shared/` (CR-UI-1), not in `timeline/`.
- CSS units: `--x` and `--tx` are `<length>` written with `px`, `--k` is `<number>`; all three registered with `@property`; the mark transform is `translate3d(calc(var(--x) * var(--k) + var(--tx)), 0, 0)`; two lengths are never multiplied. TT-68 runs in Playwright, because jsdom does not compute `calc`.
- Placement runs over the query range, only on zoom commit or new data, never on pan or a tile load (TT-9).
- Zero React renders of the lanes during a gesture or a pointer move; exactly one commit on settle (TT-10, TT-12). Count renders with a test-only counter, not by reading timings.
- The web computes no figure. It does geometry and wording only (frozen 15.3); no verdict words.
- Property tests use a seeded PRNG in plain TypeScript: no new dependency of any kind.

Tests: tier RT4 (a public route changes shape; the page changes). Required once after the last edit, from the checkout root: the PLAN's "Exit gate" block. Full-suite budget: 2 runs. Record each run (command, result, UTC time, SHA) in report heading 6.
Retry budget: 2 fix cycles per failing gate; the same failure twice stops.

Hard rules:
- Never push to `main`, force-push, merge, or mark the PR ready. Open one draft PR from your branch to `main`, titled "Timetable v2 Slice 1b: placement, gestures and the v2 client", with a body linking the PLAN and your report.
- No secrets in files, commits, prompts or logs. No live provider call in any test. No CoinGecko value in any file, log or test output (F-3).
- Never run `uv sync` (it drops the owner's groups): use `uv run --project api` with `UV_FROZEN=1`. Never `pnpm add` or `pnpm update`. No service restart, no Task Scheduler change, no pull or build in the live checkout.
- Implement the PLAN only. If the specs and the PLAN do not answer a design question, stop and report. Do not invent an answer.

Report: `F/slice-1b-client_REPORT_<dd-mm-yy>.md` with 11 headings: 1 Task ID, 2 Outcome (done, partial or failed), 3 Summary (10 lines or fewer), 4 Files changed, 5 Commits (SHAs, branch), 6 Tests run, 7 Tests NOT run (and why), 8 Deviations, 9 Blockers, 10 Follow-up, 11 Context cost. Also fill the PLAN's phase-loop and "Verification evidence" rows.
Stop and report at `review` if: an irreversible or outward-facing action, scope expansion, an unverifiable condition, a gate failing twice, or any doubt.
Autonomy: commit per step, push your branch and open one draft PR without asking. Nothing outside your checkout.
