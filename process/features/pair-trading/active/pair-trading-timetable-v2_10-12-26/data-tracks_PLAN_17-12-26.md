# Data tracks PLAN: T-1 unlock curation + T-2 governance spaces + watch-api grace (17-12-26)

One branch `claude/pt-data-tracks` (from `main`), one draft PR, one report. Owner rule 16-12-26: bundle work; the builder self-fixes within this PLAN. Runs beside PR #313 (Bundle C): touches none of its files.
Why now: timetable spec 12 and Q6: T-1 and T-2 must finish before Slice 6 (next bundle) so event cohorts are populated.

Read: timetable spec 12 (`pair-trading-timetable-v2_SPEC_10-12-26.md`); contracts REF 12 and 12.5 (`../pair-trading_16-11-26/pair-trading-contracts_REF_16-11-26.md`); Phase 06 report "Stage 1 B02" section (how batches were curated and approved); `process/features/pair-trading/backlog/per-run-burst-vs-share_NOTE_09-12-26.md`.

## Part 1: T-1 unlock curation (all remaining coins, batch B03)
Facts on main: `identity.json` has 76 coins; 21 have `unlock_schedules/<coin_id>.json`; 55 do not. Format, validator and review script exist (`unlock_schedules.py`, `api/scripts/pair_trading_unlock_review.py show|approve|check`). Approval is per entry and is the owner's.
1. For each of the 55 coins: read the project's own pages only (docs, tokenomics page, foundation post, official vesting contract page), exactly as B01-B02 did. Write the entry with the kind (`one-off`, `step-change`, `continuous-emission`, rate row per REF 12.5) or outcome `no-schedule-published` / `no-schedule-stated` / `unreadable-bot-check`, the cited URL, the quoted label in the page's exact wording (O-P06-QUOTE), and no CoinGecko value (F-3). Never an aggregator (TokenUnlocks, CryptoRank, etc.) as a source. Stablecoins and wrapped assets: `no-schedule-published` with the reason.
2. Each cited host becomes a watch row in `sources.json` (same shape as the B02 rows, `c88d39c`), state not approved until the owner approves.
3. `check` must report 0 problems. Leave every new entry UNAPPROVED.
4. Produce `process/features/pair-trading/active/pair-trading-timetable-v2_10-12-26/data-tracks_B03-review_17-12-26.md` (also copy it to the PR description): one row per coin (coin, outcome/kind, events count, cited URL, quoted label, a tick box), plus the new watch hosts. Then STOP for the owner (the one planned pause). The owner ticks; then run `approve --batch B03 --on <day> --coins <ticked>` and `check` again (21 + ticked effective).

## Part 2: T-2 governance spaces and per-space paging
Facts on main: `governance_spaces.json` maps 3 coins (aave, uniswap, arbitrum), evidence `owner-check`; `headlines_json.SPACES` repeats them and `headline_tag_rules.json` tags them (test-pinned equal). `SNAPSHOT_QUERY` reads `proposals(first: 50, where: {space_in: ...})`, the 50 newest across all spaces. Host share `hub.snapshot.org` in `budget_shares.json` (100 requests/min without a key); job interval 300 s (`headlines_jobs.py:28`).
5. For each universe coin, find its Snapshot space only via the project's own site or docs linking to it (evidence method `project-link`, the linking URL, checked_at). No link found: no row. Rows land with status `proposed`, not `verified`, and go on the same review file for owner ticks; ticked rows become `verified`.
6. One source of truth: `headlines_json.SPACES` and the tag rules are derived from (or test-pinned to) the verified rows, as today.
7. Per-space paging: one request per space per run, `first: 50` for that space, newest first, with a persisted rotation cursor so one run's burst stays within the host share minus headroom inside the 30 s acquire timeout (burst rule in the note; same pattern as PR #277). State the per-run burst and the cycle length (how long a full rotation over all spaces takes) in the report. Tests: burst <= share window tokens, rotation covers every space, cursor survives restart, no live call.

## Part 3: watch-api startup grace
Facts (live log 16-12-26): mysite-api now needs about 3 min to listen; `deploy/watch-api.ps1` (every 2 min) escalates on one failed probe (hysteresis default 1), restarts the task while the first uvicorn is still starting; the second exits 3 (port in use), the API runs as an orphan PID, task state "Ready", and a false Telegram DOWN fires. Seen 09:23, 15:47, 16:45 UTC+1.
8. Add a startup grace: no restart while the mysite-api task's process started less than `ApiStartGraceMinutes` ago (config key, default 5) and is alive; probes still run and log "starting". Keep the existing hysteresis setting. Guard test in `api/tests/deploy/` (shape test like `test_deploy_config_shape.py`) for the new key, its default and the grace branch.
9. Optional, report only: measure API import/startup time in a cloud run (`python -X importtime` or a timed `TestClient(app)` start) and name the top 5 costs. No code change for it in this PR.

## Decisions (D-T-1 to D-T-5, owner to accept)
- D-T-1 One batch B03 covers all 55 remaining coins (not B03-B08), with one owner review pause.
- D-T-2 Project-own sources only, as B01-B02; no aggregator.
- D-T-3 Governance spaces need a link from the project's own site; owner ticks them on the same review file.
- D-T-4 Snapshot paging per space with rotation; burst checked against the share, not the averaged rate.
- D-T-5 watch-api grace by process age (default 5 min) instead of raising hysteresis, so real outages still alert on the first probe once the grace has passed.

## Untouched
Every file of PR #313; `api/analytics/**` except reading; `web/**`; `api/main.py`, `pyproject.toml`, `uv.lock`, lockfiles, `.github/**`, specs, `CLAUDE.md`, `AGENTS.md`, `process/context/**`; `sync-main.ps1`, `start-api.ps1` (unless step 8 cannot work without a one-line read; then stop and ask).

## Checks
Per step: touched tests only. End: `pair_trading_unlock_review.py check` (0 problems), full api pytest once, `tooling_guards`. No E2E needed (no web change). No live provider call in tests; research fetches happen outside tests and write no page body to disk.

## Phase loop
| Phase | Result | When |
|---|---|---|
| PLAN | written by planner | 17-12-26 |
| Owner accept D-T-1..5 | pending | |
| EXECUTE part 1-3 | builder | |
| Owner B03 + spaces ticks | | |
| Review | planner | |
