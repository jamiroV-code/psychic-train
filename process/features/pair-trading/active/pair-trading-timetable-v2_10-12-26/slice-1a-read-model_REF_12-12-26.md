ROLE: WORKER
You are a WORKER: direct lane. Do not orchestrate, do not spawn sessions or subagent chains, load only the files listed below; this overrides any orchestrator wording in CLAUDE.md or elsewhere. omp does not show you CLAUDE.md, so the hard rules are written here.

Task: TTv2-1a - Timetable v2 Slice 1a, the server read model for `/api/pair-trading/timeline` (PLAN steps 1 to 11).
Acceptance: TT-1 to TT-6, TT-67 and T1a-1 to T1a-22 green as slice spec section 6 defines them; v1 `/timeline` stays the default and byte-identical; every existing gate green; one draft PR open; report written.
Approval: this envelope is the owner's ENTER EXECUTE MODE for Slice 1a (PLAN PVL Gate: PASS, 12-12-26).

Branch: `claude/timetable-v2-slice-1a`, created from the tip of `origin/claude/timetable-v2-slice-1a-step-zero` (`61a378b` or later), not from `main`: that branch holds the Step Zero tool, both specs, the PLAN and this envelope (`F/slice-1a-read-model_REF_12-12-26.md`).
Where: an omp isolated checkout or a new git worktree. Never the live checkout `C:\Users\jamir\Documents\my_site`, never `C:\Users\jamir\Documents\my_site-pair-trading` (it has untracked work), never write under `C:\Users\jamir\AppData\Local\my_site\data\cache`. An isolated checkout may start with no remote: add `origin` = `https://github.com/jamiroV-code/psychic-train.git`, fetch, push only your branch; `gh` needs `-R jamiroV-code/psychic-train`. Publish from your checkout only.

Read, in this order (F = `process/features/pair-trading/active/pair-trading-timetable-v2_10-12-26/`):
1. `F/slice-1a-read-model_PLAN_12-12-26.md`: steps, blast radius, exit gate.
2. `F/pair-trading-timetable-v2_slice-1a_SPEC_12-12-26.md` (rev 2.4): the design (section 4) and the tests (section 6). Normative.
3. `F/slice-1a-read-model-pvl-iteration-001_REPORT_12-12-26.md`: why the build must read each file once.
4. `F/pair-trading-timetable-v2_SPEC_10-12-26.md` (frozen): only the sections the slice spec cites.
Only if needed: `process/context/architecture.md`, `process/context/operating-instructions.md`, `process/context/tests/all-tests.md`.

Owned files (the PLAN's blast radius): `api/analytics/pair_trading/timeline_{index,select,wire,supply}.py`; `api/middleware/**`; `api/routers/pair_trading/timeline.py`; `api/models/pair_trading/timeline.py`; `api/main.py`; `api/pyproject.toml`; `api/uv.lock`; `api/analytics/pair_trading/{supply,unlock_revisions,headlines,governance}.py` for the pure-mapper split only; new and PLAN-named files under `api/tests/pair_trading/`; `F/slice-1a-read-model_REPORT_<dd-mm-yy>.md`; the phase-loop and evidence rows of the PLAN.
Forbidden: `web/**`; `api/data/**`; collectors, jobs and every store write path; `sources.json`; `selection.ts`; `unlock_measures.py`; `conditions.py`; `api/analytics/pair_trading/timeline.py` (v1 `compose`); both specs; `CLAUDE.md`; `AGENTS.md`; `.github/**`; `process/context/**`; `main`.

How to work: PLAN steps in order, TDD. For each step: write its failing tests, make them pass, run them plus `api/tests/pair_trading` and `api/tests/tooling_guards`, then one commit. Step 11 (timed check on the owner's data copy) is yours only if port 8150 is free: API with `SCREENER_CACHE_ROOT` = the copy `C:\Users\jamir\Documents\step0-copy\cache`, `SCREENER_REFRESH_WORKER=0` and `PAIR_TRADING_COLLECTOR=0`, a fresh process for the cold figure, `Server-Timing` read for TT-1 and T1a-18. Otherwise record it as not run.

Settled points (do not reopen):
- The build reads each partition file once. It never calls `supply.unlocks`, `supply.unlock_events`, `unlock_revisions.history`, `load_supply`, `load_price`, `bar_store` or `conditions.build_conditions`; pure mappers are split out of Phase 06 and v1 keeps calling them (T1a-22).
- `/timeline` is one `async def` route. `?v=2` is the zero-I/O snapshot path. The default v1 branch runs entirely in `await anyio.to_thread.run_sync(...)`: universe load, checks, `compose()`, then `TypeAdapter(TimelineResponse)` validate and `dump_json(by_alias=True)`, returned as a `Response` (T1a-1).
- `Server-Timing`: exactly `snap` (with `desc="g<gen>"`), `slice`, `facets`, `ser`, `tot`; pure ASGI; `Timing-Allow-Origin` echoes a configured origin only, with `Vary: Origin`.
- Size at `asof` follows Phase 06 `load_supply` in its order (spec 4.6.1, CR-1a-12). `known_at` of an archive day is D+1 00:00 UTC.
- `orjson==3.11.9` with `OPT_SERIALIZE_NUMPY`, `response_model` kept, never `ORJSONResponse`; `hypothesis==6.173.2` in `dev` only.
- Fingerprints come from `os.stat`, never `DirEntry.stat` (`st_ino` is 0 on Windows); `seg_part` is `uint16`.

Tests: tier RT4 (public API, site-wide middleware). Required once after the last edit, from the checkout root, with `UV_FROZEN=1`: the PLAN's "Exit gate" block, plus `cd web; pnpm build:islands` and `cd web; pnpm test:e2e`. Full-suite budget: 2 runs. Record each run (command, result, UTC time, SHA) in report heading 6.
Retry budget: 2 fix cycles per failing gate; the same failure twice stops.

Hard rules:
- Never push to `main`, force-push, merge, or mark the PR ready. Open one draft PR from your branch to `main`, titled "Timetable v2 Slice 1a: server read model", with a body linking the PLAN and your report.
- No secrets in files, commits, prompts or logs. No live provider call in any test. No CoinGecko value in any file, log or test output (F-3): supply values stay in memory.
- Never run `uv sync` (it drops the owner's groups): use `uv run --project api` with `UV_FROZEN=1`. No service restart, no Task Scheduler change, no pull or build in the live checkout.
- Implement the PLAN only. If the specs do not answer a design question, stop and report. Do not invent an answer.

Report: `F/slice-1a-read-model_REPORT_<dd-mm-yy>.md` with 11 headings: 1 Task ID, 2 Outcome (done, partial or failed), 3 Summary (10 lines or fewer), 4 Files changed, 5 Commits (SHAs, branch), 6 Tests run, 7 Tests NOT run (and why), 8 Deviations, 9 Blockers, 10 Follow-up, 11 Context cost. Also fill the PLAN's phase-loop and "Verification evidence" rows.
Stop and report at `review` if: an irreversible or outward-facing action, scope expansion, an unverifiable condition, a gate failing twice, or any doubt.
Autonomy: create the branch, commit per step, push your branch and open one draft PR without asking. Nothing outside your checkout.
