ROLE: WORKER
You are a WORKER: direct lane. Do not orchestrate or spawn sessions or subagents; load only the files below. This overrides any orchestrator wording elsewhere. omp does not show you CLAUDE.md; its hard rules are below.

Task: Bundle D, the final Pair Trading bundle, four parts in one run: Part 1 Timetable v2 Slice 6 (footprints, event-aligned view, spans, research export), Part 2 PT-UI-5 (journal, small multiples, permalinks, section export), Part 3 PT-Supply-PIT, Part 4 Timetable v2 Slice 7 + PT-UI-6 (375 px, touch, axe, copy, Appendix B, perf, mutation).
Acceptance: TT-48, TT-52 to TT-62, TT-74 to TT-77; UI-35 to UI-40, UI-52, UI-53; UI-41; TT-63 to TT-66, UI-42 to UI-44, UI-68 green; every existing gate green or within the PLAN baseline; one draft PR; one short report.
Approval: this envelope is the owner's ENTER EXECUTE MODE for Bundle D (decisions D-D-1 to D-D-6 accepted by the owner, as the PLAN's phase-loop row records).

Branch: `claude/bundle-d` on origin (`main` at 60bdd4b plus the PLAN and this envelope). Check it out; if `main` moved, `git merge origin/main` first. Do not branch again.
Where: an omp isolated checkout or a new git worktree. Never the live checkout `C:\Users\jamir\Documents\my_site`, `my_site-pair-trading`, `my_site-narrative-onboarding-a`, or anything under `C:\Users\jamir\AppData\Local\my_site\data\cache`. With no remote: add `origin` = `https://github.com/jamiroV-code/psychic-train.git`, push only your branch; `gh` needs `-R jamiroV-code/psychic-train`.

Read (F = `process/features/pair-trading/active/pair-trading-ui-upgrade_12-12-26/`):
1. `F/bundle-D_PLAN_18-12-26.md`: order, decisions, checks, gates. It names the spec sections each part must meet.
2. Only those spec sections, from `F/pair-trading-ui-upgrade_SPEC_12-12-26.md` and the timetable spec `process/features/pair-trading/active/pair-trading-timetable-v2_10-12-26/pair-trading-timetable-v2_SPEC_10-12-26.md`. Normative.
3. The code each step touches. Read a file only when the step needs it.

Forbidden: the PLAN's "Untouched" list; the specs, `CLAUDE.md`, `AGENTS.md`, `.github/**`, `process/context/**`, `main`.

How to work (owner rules 15-16-12-26):
- Parts in order 1, 2, 3, 4; push after each part so CI runs; steps in the PLAN's order, tests first; after each step run ONLY that step's tests; one commit per step.
- If the session nears its limit, finish the current step, push, and add a short "Resume at step N" note to the report; the next session continues from it on the same branch.
- At the end of each part, run that part's check (PLAN). Full suites and the full E2E once, at the end.
- Every pytest run: `--tb=short --no-header -rfE 2>&1 | tail -n 60`; open one full traceback only if the short one is not enough.
- Fix failing checks yourself within the PLAN (2 fix cycles per check). Gate choices for new API values follow the PLAN's "Gates" section; decide them yourself and note them in the report.
- Stop only for: a design question the specs and PLAN do not answer, a needed Untouched file, a check failing twice, an irreversible or outward action, free memory under 1.5 GB.

Settled points:
- Python computes every figure; the web places served values. Missing values show their phrase, never 0.
- No new dependency except the dev package `@axe-core/playwright` in Part 4 step 13 (exact version, lockfile committed); no other `pnpm add`. `numpy`, `scipy`, `pyarrow` are already in `api/uv.lock`. No verdict word in text or payloads; "alpha" is in `COMOVE_WORDS`; "passive" is forbidden in tracked source.
- `tl_asof` has one writer (the shell's control).
- Quality bar unchanged by bundling: every acceptance row listed above gets its named test; no criterion is dropped or weakened to save time. If one cannot be met, stop and report it.
- Every footprint, study and export figure is computed in Python and golden-tested with exact numbers before its UI; the web never recomputes. No inference statistics (no t, p, abnormal returns, confidence bands). No countdown wording.
- Seed clock: use `bar_clock(facts)` for any new seeded instant (Bundle B fix).

Hard rules:
- Never push to `main`, force-push, merge, or mark the PR ready. One draft PR titled "Pair Trading Bundle D: timetable Slices 6 and 7, discovery layer, supply point-in-time".
- Never run tests, a dev server or a browser in the live checkout. One heavy job at a time.
- No secrets in files, commits, prompts or logs. No live provider call in any test. No CoinGecko value in any file, log or test output (F-3).
- No API restart, no service or Task Scheduler change.
- Never `uv sync` (use `uv run --project api`, `UV_FROZEN=1`), `pnpm update`, or any `pnpm add` other than step 13.

Report: `F/bundle-D_REPORT_<dd-mm-yy>.md`, at most two pages: outcome, per part what was built, checks with results (command, result, UTC, SHA), deviations, gate choices, follow-ups. Fill the PLAN's phase-loop row.
Autonomy: commit per step, push your branch, open the draft PR without asking. Nothing outside your checkout.
