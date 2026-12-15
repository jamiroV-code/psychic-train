ROLE: WORKER
You are a WORKER: direct lane. Do not orchestrate or spawn sessions or subagents; load only the files below. This overrides any orchestrator wording elsewhere. omp does not show you CLAUDE.md; its hard rules are below.

Task: PT-UI-2a, first of three PT-UI-2 PRs: the /pair-trading tab row (Screen, Conditions, Headlines) with the market context bar on one shared /conditions request; the Conditions tab (market measures plus the timetable's btc-vs-average and share-above-average series); the Headlines tab (lanes moved out of the layout, 20 per lane then "Show 20 more") and the shell's one-line headline count (computed in Python on /section); the section-wide "As known on" control and banner replacing the Timeline's own; live-only notes; plot stages on the comparison surface; load order (PLAN steps 0 to 9).
Acceptance: UI-10, UI-17, UI-46, UI-47 (/pair-trading half), UI-56, UI-58, UI-62 (UI spec section 13) and P2a-1 to P2a-12 (PLAN; UI-59 moved to 2b at review) green; every existing gate green or within the R1 baseline; one draft PR open; report written.
Approval: this envelope is the owner's ENTER EXECUTE MODE for PT-UI-2a (PVL done; D-P2-1 to D-P2-11 accepted by the owner 14-12-26, review conditions written into the PLAN).

Branch: `claude/pt-ui-2a-tabs` on origin: `main` after PR #298 plus one commit with the PLAN and this envelope. Check it out; do not branch from `main` again.
Where: an omp isolated checkout or a new git worktree. Never the live checkout `C:\Users\jamir\Documents\my_site`, `my_site-pair-trading`, `my_site-narrative-onboarding-a`, or anything under `C:\Users\jamir\AppData\Local\my_site\data\cache`. With no remote: add `origin` = `https://github.com/jamiroV-code/psychic-train.git`, push only your branch; `gh` needs `-R jamiroV-code/psychic-train`.

Read, in this order (F = `process/features/pair-trading/active/pair-trading-ui-upgrade_12-12-26/`, T = `process/features/pair-trading/active/pair-trading-timetable-v2_10-12-26/pair-trading-timetable-v2_SPEC_10-12-26.md`):
1. `F/PT-UI-2a_PLAN_14-12-26.md`: decisions D-P2-1 to D-P2-11, blast radius, Step 0, steps, criteria, exit gate.
2. `F/pair-trading-ui-upgrade_SPEC_12-12-26.md` (rev 2.3), only sections 4.1, 4.2, 5.3, 5.4, 6.14, 7.1 (first bullet), 7.4 (first bullet), 7.9, 9.1, 11, 12, 13 (the rows the PLAN names), 17, 18. Normative.
3. `T` section 4.5 only (the banner wording).
4. `F/PT-UI-1_REPORT_14-12-26.md` headings 8 and 10 (what PT-UI-1 left for this slice).
5. The code you change: every file of the PLAN's blast radius (New and Changed), plus, read only: `api/models/pair_trading/common.py`, `timeline/context-tiles.ts`, `web/lib/pair-trading/view-params.ts`, `web/lib/api/pair-trading/timeline.ts`, `web/lib/__tests__/freshness-coverage-guard.test.ts`.

Owned files: the PLAN's blast radius (New and Changed); `F/PT-UI-2a_REPORT_<dd-mm-yy>.md`; the PLAN's phase-loop and evidence rows.
Forbidden (P2a-1): every `api/**` file except the four of the PLAN's "Changed (api)" and `api/tests/**`; `web/lib/pair-trading/selection.ts`, `view-params.ts`; `web/app/globals.css`, `web/app/layout.tsx`, `AppNav.tsx`, `FreshnessStrip.tsx`, `web/components/chart/ChartStatus.tsx`; `web/playwright.config.ts`, `web/e2e/route-inventory.ts`; `web/islands/**`, `web/vite.islands.config.mjs`, `web/lib/island-loader.ts`; every file under `web/components/pair-trading/timeline/` except `TimelineSection.tsx`, `TimelineContextControls.tsx` and their tests; `web/lib/api/pair-trading/timeline.ts`, every `web/lib/types/pair-trading/*` file except `universe.ts`; `web/package.json`, `web/pnpm-lock.yaml`; the specs, `CLAUDE.md`, `AGENTS.md`, `.github/**`, `process/context/**`, `main`.

How to work: Step 0 first; record R1 to R7 in the report; a failing R-check stops you where its row says so. Then steps 1, 2, 3, 4a, 4b, 5 to 9 in order, TDD: write the step's failing tests, make them pass, run them plus `pnpm --filter web test` and `pnpm --filter web exec tsc --noEmit` (step 4a: the new pytest file and `api/tests/pair_trading -k "section or headline"` with `UV_FROZEN=1`), then one commit per step.

Settled points (do not reopen):
- This is 2a of three PRs: no column groups, distribution blocks, events group, scatter, Coverage tab, coin drawer, island changes or tick rules.
- Tabs are links with `aria-current="page"`; an unbuilt `pt_tab` opens Screen with one note and keeps every URL key. Only the open tab is mounted; leaving it aborts its requests and a late response sets no state. One `/conditions` request per load, shared by the bar and the Conditions tab (`ConditionsProvider`); the Pair page keeps its own fetch.
- One "As known on" control, in the shell; the Timeline's form and banner go. `TimelineSection` reads `tl_asof` from the URL each render; its writer leaves the key alone. Banner: `T` 4.5's words exactly, plus " The share uses today's coin list." whenever the share is shown (Timeline or Conditions). While `tl_asof` is set, live-only blocks say "live values; 'as known on' does not apply here"; `ChartStatus` is unchanged.
- Headline count is Python: `/section` gains `headlines_24h` (items first seen in the last 24 h, all lanes; lanes collected of approved; failure = named state with `null`, never 0). The web prints it and makes no `/headlines` request outside the Headlines tab. On the Pair page it links to the "Tagged headlines" blocks; `LegEvidencePanel.tsx` gets only block `id`s and its error line moved to `BlockFailed`.
- Conditions series: `/timeline/context` (no legs, `tf=1d`, quarter tiles, 365 days ending at `tl_asof` or now) via Slice 2's tile path (`contextTiles`, `mergeTiles`, `useTileLoader`) and `fmtValue`, with hatched gaps, a `ChartStatus` and the share's "today's coin list" note in both modes. The web computes no figure (D-2); a missing value shows its served phrase, never 0. No verdict words; "passive" is forbidden in tracked source.
- Lanes print "Showing 20 of N · Show 20 more"; focus stays on the button. New E2E tests sit in named `describe` blocks.

Tests: tier RT4. Required once after the last edit, from the checkout root: the PLAN's "Exit gate" block. Full E2E budget: 2 runs. Record each run (command, result, UTC time, SHA) in heading 6. If free memory is under 1.5 GB, run only the E2E files of D-P2-11, say so in heading 7; the planner runs the full suite in the cloud.
Retry budget: 2 fix cycles per failing gate; the same failure twice stops.

Hard rules:
- Never push to `main`, force-push, merge, or mark the PR ready. Open one draft PR from your branch to `main`, titled "Pair Trading UI upgrade PT-UI-2a: tabs, context bar, Conditions and Headlines tabs, As known on", with a body linking the PLAN and your report.
- Never run tests, a dev server or a browser in the live checkout. Run one heavy job at a time (full E2E, full pytest, a build; never two at once), close every browser and dev server you start, and stop and report if free memory falls below 1.5 GB.
- No secrets in files, commits, prompts or logs. No live provider call in any test. No CoinGecko value in any file, log or test output (F-3).
- No API restart and no service change: the owner restarts `mysite-api` after merge.
- Never `uv sync` (use `uv run --project api`, `UV_FROZEN=1`), `pnpm add` or `pnpm update`. No Task Scheduler change.
- Implement the PLAN only. If the specs and the PLAN do not answer a design question, stop and report. Do not invent an answer.

Report: `F/PT-UI-2a_REPORT_<dd-mm-yy>.md` with 11 headings: 1 Task ID, 2 Outcome (done/partial/failed), 3 Summary (≤10 lines), 4 Files changed, 5 Commits (SHAs, branch), 6 Tests run, 7 Tests NOT run (and why), 8 Deviations, 9 Blockers, 10 Follow-up, 11 Context cost. Fill the PLAN's phase-loop and evidence rows.
Stop and report at `review` on: an irreversible or outward action, scope expansion, an unverifiable condition, a gate failing twice, any doubt.
Autonomy: commit per step, push your branch, open one draft PR without asking. Nothing outside your checkout.
