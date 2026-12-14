ROLE: WORKER
You are a WORKER: direct lane. Do not orchestrate, do not spawn sessions or subagent chains, load only the files listed below; this overrides any orchestrator wording in CLAUDE.md or elsewhere. omp does not show you CLAUDE.md, so the hard rules are written here.

Task: TTv2-2 - Timetable v2 Slice 2: L1 anchor-pinned context series and the L1b co-movement strip on the Timeline, a new `/timeline/context` tile endpoint built on `timeline_context.py`, interval tiers, bar-close stamping and per-tier `inside_bar`, the "as known on" mode on the Timeline, the context twin table and the overview sparkline (PLAN steps 0 to 13).
Acceptance: TT-17 to TT-30 and TT-69 to TT-71 (frozen spec section 17, Slice 2 rows) and T2-1 to T2-15 (PLAN) green; every existing gate green or within the R6 baseline; one draft PR open; report written.
Approval: this envelope is the owner's ENTER EXECUTE MODE for Slice 2 once the owner has accepted PLAN decisions D2-1 to D2-15 (PLAN phase-loop row: accepted 14-12-26 with the owner's review adjustments; PVL done 14-12-26). If that row reads anything other than accepted, stop and report before Step 1.

Branch: `claude/timetable-v2-slice-2` on origin. It is `main` at `19546b1`, plus `7b72298` (the synced spec copies with FZ-5), plus one commit holding the PLAN, this envelope and `references/prototypes/zcheck.py`. Check it out; do not branch from `main` again.
Where: an omp isolated checkout or a new git worktree. Never the live checkout `C:\Users\jamir\Documents\my_site`, never `C:\Users\jamir\Documents\my_site-pair-trading` or `my_site-narrative-onboarding-a` (other work), never write under `C:\Users\jamir\AppData\Local\my_site\data\cache`. An isolated checkout may start with no remote: add `origin` = `https://github.com/jamiroV-code/psychic-train.git`, fetch, push only your branch; `gh` needs `-R jamiroV-code/psychic-train`. Publish from your checkout only.

Read, in this order (F = `process/features/pair-trading/active/pair-trading-timetable-v2_10-12-26/`):
1. `F/slice-2-context_PLAN_14-12-26.md`: research check RC-1 to RC-11, decisions D2-1 to D2-15, blast radius, Step 0 checks, steps, criteria, exit gate.
2. `F/pair-trading-timetable-v2_SPEC_10-12-26.md` (frozen), only R.0 (FZ-1 to FZ-5) and sections 3.2 to 3.4, 3.8, 3.10, 4.1, 4.2, 4.5, 5.0 to 5.2, 7.2 (context row), 7.4, 10.2 (last paragraph), 10.3, 10.6, 16 and 17 (Slice 2 rows). Normative.
3. `F/references/prototypes/zcheck.py`: the spread and hedge-ratio computation to port, with its checks.
4. The code you change or import: `api/analytics/pair_trading/{anchors.py, pair.py, conditions.py, co_movement.py, timeline_wire.py}`, `api/analytics/cointegration/stats.py` (`ols_fit`), `api/data/pair_trading/bar_store.py` (`read_usd_bars_many`, `RETENTION`, `_load_summary`), `api/routers/pair_trading/timeline.py`, `api/models/pair_trading/timeline.py`, `web/components/pair-trading/timeline/*`, `web/components/pair-trading/shared/ReadoutStrip.tsx`, `web/lib/{types,api}/pair-trading/timeline.ts`, `web/lib/pair-trading/view-params.ts` (read only).
Only if needed: `process/context/operating-instructions.md`, `process/context/tests/all-tests.md`, `F/slice-1b-client_REPORT_13-12-26.md` (the 1b E2E baseline).

Owned files: the PLAN's blast radius (New and Changed, api and web); `F/slice-2-context_REPORT_<dd-mm-yy>.md`; the PLAN's phase-loop and evidence rows.
Forbidden: `web/components/pair-trading/evidence/LegEvidencePanel.tsx`; `web/app/pair-trading/layout.tsx`; `web/lib/pair-trading/{selection.ts, view-params.ts, links.ts}`; `globals.css`; `api/analytics/pair_trading/{conditions.py, pair.py, anchors.py, co_movement.py, timeline.py, timeline_index.py, timeline_select.py, timeline_supply.py}`; `api/analytics/cointegration/stats.py`; `/conditions`, `/pair`, `/evidence`; `web/package.json` and `web/pnpm-lock.yaml`; `api/pyproject.toml` and `api/uv.lock`; collectors, jobs, store write paths, `sources.json`; the islands; both specs; `CLAUDE.md`; `AGENTS.md`; `.github/**`; `process/context/**`; `main`.

How to work: Step 0 first and record R1 to R6 in the report; a failing R-check stops you where its row says so. Then steps 1 to 12 in order, TDD: write the step's failing tests, make them pass, run them plus `api/tests/pair_trading` (api steps) or `pnpm --filter web test` and `pnpm --filter web exec tsc --noEmit` (web steps), then one commit per step. Step 13 (timed check on the owner's data copy) is yours only if ports 8150 and 3150 are free: API with `SCREENER_CACHE_ROOT` = `C:\Users\jamir\Documents\step0-copy\cache`, `SCREENER_REFRESH_WORKER=0`, `PAIR_TRADING_COLLECTOR=0`; otherwise record it as not run.

Machine load: the owner's PC rebooted twice on 13-12-26 under a web build plus a headless browser while it served the site (about 0.9 GB of 8 GB free). Run one heavy job at a time (full E2E, full pytest, a build; never two at once), close every browser and dev server you start, and stop and report if free memory falls below 1.5 GB. Record in the report on which machine each E2E run ran.

Settled points (do not reopen):
- The fifteen PLAN decisions as the owner settled them (PLAN "Decisions taken in this plan").
- Python computes every number: rebasing, z, β, correlations, ratios, averages, shares, counts, coverage and every flag. The web picks the tier from the window width and draws; it computes no figure.
- `spread-standardized` uses exact centred window moments with NaN-aware reductions on paired bars, `ddof = 1` on the valid count, coverage `used >= ceil(0.8 × expected)` (FZ-3); never prefix sums; never a full-sample β. Golden tolerance 1e-9.
- `z_fit` is in the tile cache key (FZ-2). `same` is the default (FZ-1).
- The anchor is resolved once on the 1h grid; tiers never move it. Under `asof` it is resolved with `now = asof`, and a custom anchor after `asof` is refused (D2-1). The point at `t = anchor` is the anchor point, exactly 100, from the anchor bar's opens; every other point is a bar close (D2-2).
- The context tile cache is bounded (256 tiles) and thread-safe, its own instance of the `screen.cached` pattern; client tiles are keyed by tier, tile, channels, anchor, `z_l`, `hedge`, `z_fit` and `asof` (D2-15).
- `ContextSeriesResponse` carries `chart_health`, `sources` and `generated_at`; L1 and L1b each mount `<ChartStatus />`; the guard files named in the PLAN's blast radius are yours to extend, never to weaken.
- The key `tl_asof` is parsed and written only through `view-params.ts` (`readAsof`, `writeAsof`).
- No band, threshold line, fill or colour by value on L1 or L1b; no "decoupled", "strong", "weak", "score" or "signal" in any key, value or text.
- `timeline_context.py`'s numerical functions take arrays and return arrays and codes, with no I/O: the UI slices import them.
- Property tests may use `hypothesis` (already a dev dependency) or a seeded PRNG; no new dependency of any kind.

Tests: tier RT4 (a new public endpoint, a changed page, new numerics). Required once after the last edit, from the checkout root: the PLAN's "Exit gate" block. Full-suite budget: 2 runs. Record each run (command, result, UTC time, SHA, machine) in report heading 6.
Retry budget: 2 fix cycles per failing gate; the same failure twice stops.

Hard rules:
- Never push to `main`, force-push, merge, or mark the PR ready. Open one draft PR from your branch to `main`, titled "Timetable v2 Slice 2: L1 and L1b context", with a body linking the PLAN and your report.
- No secrets in files, commits, prompts or logs. No live provider call in any test. No CoinGecko value in any file, log or test output (F-3).
- Never run `uv sync` (it drops the owner's groups): use `uv run --project api` with `UV_FROZEN=1`. Never `pnpm add` or `pnpm update`. No service restart, no Task Scheduler change, no pull or build in the live checkout.
- The word "passive" is forbidden anywhere in tracked source, comments included (`api/tests/tooling_guards/test_perp_label_scope.py`).
- Implement the PLAN only. If the specs and the PLAN do not answer a design question, stop and report. Do not invent an answer.

Report: `F/slice-2-context_REPORT_<dd-mm-yy>.md` with 11 headings: 1 Task ID, 2 Outcome (done, partial or failed), 3 Summary (10 lines or fewer), 4 Files changed, 5 Commits (SHAs, branch), 6 Tests run, 7 Tests NOT run (and why), 8 Deviations, 9 Blockers, 10 Follow-up, 11 Context cost. Also fill the PLAN's phase-loop and "Verification evidence" rows.
Stop and report at `review` if: an irreversible or outward-facing action, scope expansion, an unverifiable condition, a gate failing twice, or any doubt.
Autonomy: commit per step, push your branch and open one draft PR without asking. Nothing outside your checkout.
