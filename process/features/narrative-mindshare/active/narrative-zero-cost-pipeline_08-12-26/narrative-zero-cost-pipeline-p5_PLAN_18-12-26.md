# PLAN P5 (final narrative brief): calibration, YouTube/Farcaster list cards, P3 carry-overs

- Task: narrative-zero-cost-pipeline P5 plus the remaining list and clean-up work, as one brief (owner 18-12-26: "aim to finish the whole section soon"). Branch `claude/narrative-p5`, cut from the PR #314 head 10d044f3; merge main after #314 merges (step 1). One PR.
- SPEC: FR-26 to FR-30, AC-13, AC-14, AC-15, AC-20 (read-out), B8, PL-9/PL-10. RESEARCH: R9.1 to R9.8, F-12, V-11 to V-16. Lean plan (PVL waived for token cost): Gate: PASS (planner check).
- After this PR the narrative program is complete in code. What remains is owner-only: switch-ons, keys, list approvals in Telegram, the v3->v4 switch (Q3), and reading the first calibration table (18-01-27 reminder; diagnostics only until T_eff >= 26).

## Decisions

| # | Decision | Why |
|---|---|---|
| D5-1 | **Calibration is a pure package** `api/analytics/attention/calibration/` (`labels.py`, `clean_days.py`, `folds.py`, `stats.py`, `objective.py`, `gates.py`, `register.py`, `report.py`), no network, no pandas writes outside cache.py. | Testable with synthetic worlds (AC-14). |
| D5-2 | **Labels** L-1 `ln(close(t+H)/close(t)) - ln(btc(t+H)/btc(t))`, H in {3, 7, 14, 30}, from the `close_1d` store (P0 close archive; backfilled closes allowed as labels, flag kept). Missing close = missing label, never 0. L-2 and L-3 per R9.1 as diagnostics only. | R9.1, T-19. |
| D5-3 | **Clean coin-days** exactly R9.3 rules 1 to 4: frozen record that day (live `signals/` and each `signals_shadow/<profile>/`), every input has an evidence row and passes `known_at_time` (no backfilled input point), matured horizon, state ok for the composite's sources. Membership = that day's frozen record (and the point-in-time universe record when present). Records frozen under a different freeze timing are not mixed without a flag in the report. | AC-13, R9.2, R9.3. |
| D5-4 | **Method** R9.5: purged walk-forward folds, purge H-1, embargo `max(7, ceil(0.01 T))`; ranking and winsorising fitted per training fold only; IC per day (Spearman); Newey-West lag H-1; circular block bootstrap block H (seeded RNG, fixed seed, deterministic); DSR > 0.95 and BH q < 0.05 with M = number of register records; PBO < 0.25 via CSCV; F-12 objective with weights in [0, 0.35], sum 1, `lambda = lambda0 / sqrt(T_eff/12)` (lambda0 = 1.0, constant in code), prior w0 = the v4 weights normalised; at most 5 points per quarter per source. Grid: the 24 cells of V-12 (B_min {5, 8, 12} x k {3, 5} x rising {25, 35} x trigger {50, 60}); every cell run is one register record. | AC-14, V-11 to V-16. |
| D5-5 | **Leakage canary**: every run adds a feature equal to the future label; the run must refuse it (fold-local check) and record `leak-refused`; if the canary ever scores, the whole report is `error`. | AC-13, T-20. |
| D5-6 | **Trial register** R9.6: append-only JSONL `<DataRoot>/attention/calibration/trials.jsonl`, `daily_facts` write pattern (OS lock, fsync, torn-tail tolerant, allowlisted keys) but never pruned; each record carries `prev_hash`; a verifier detects edit, deletion and torn tail. | AC-13, T-21. |
| D5-7 | **Runs**: new runner `calibration` in `refresh_attention.py`, step added to `deploy/run-attention-refresh.ps1` after `shadow_signals`, non-fatal, runs only on Sundays (UTC) or with `--force`; writes `<DataRoot>/attention/calibration/report_<date>.json` (first write wins per date). Status per horizon: `suggestion`, `diagnostics-only` (T_eff < 26), `rejected` (a gate failed). | R9.7 weekly offline job. |
| D5-8 | **Nothing applied** (AC-15): no code path writes `discovery.json`, `discovery_v4.json` or any weights file; a guard test greps the calibration package for writes outside its own folder. Exactly one Telegram note per report through `api/data/telegram_notifier.py`, held in quiet hours (23:00 to 07:00 Brussels) and sent at the next flush; text is numbers only (no "alpha", "buy", "signal", "triggered", "confirmed"). | AC-15, D-2. |
| D5-9 | **Read-out**: route `GET /api/attention/discovery/calibration` (latest report; additive, router contract + chart health); web `CalibrationReadout.tsx` in the Discovery tab under the readiness block: table per horizon (source, current weight, suggested weight, change in points, gates 1 to 5, M, T_eff, date range), "diagnostics only" state, numbers from the API only, no horizontal scroll at 375/768/1280. No chart, so no island. | AC-15, AC-20, FR-32. |
| D5-10 | **YouTube and Farcaster list cards**: `voice_lists.initial_batch` gets `youtube` and `farcaster` branches (same shape as telegram: one batch, dry-validated with `merged_doc`, card-size check). The YouTube seed now holds 17 channels verified 17-12-26 (ids resolve, >= 4 uploads in 30 days; canaries Coin Bureau, Benjamin Cowen, Altcoin Daily). The collector still refuses until 20 are approved (`list-below-bar`), so the owner adds more by card later. Farcaster seed stays empty (validator needs 2 to 3 canaries when non-empty). The P2 seed pin in `test_p2_voices.py` was already moved by the planner (17 entries, 3 canaries, validates with provenance). | Owner research 17-12-26. |
| D5-11 | **P3 carry-over**: `discovery.ok_values_by_day` (added in #314) re-implements the gate rules next to `_gather`. Make `_gather` and `ok_values_by_day` share one per-coin per-day state function, and make sure backfilled points never count toward the history gate (B5) in both. Parity: the v3 replay and parity suites stay green unchanged. | PR #314 recheck note. |

## Out of scope
Applying any weight; the v3->v4 switch; new collectors; Telegram approve/reject buttons for weight versions (Q13 flow stays manual until a suggestion first exists; record in REPORT follow-up); Playwright runs (PC only).

## Steps
Test rule: after each step run only the touched tests (`uv run --project api --frozen python -m pytest <files> --tb=short --no-header -rfE 2>&1 | tail -n 60`; web `pnpm -C web vitest run <files>`); full api + web suites once before the PR; CI covers every push. Deterministic parametrize ids and fixed RNG seeds. `git config core.autocrlf input`.

1. `git pull`; when #314 is merged, `git merge origin/main`. Grep-verify anchors and stop if missing: `close_1d` store reader, `signal_snapshots.read_snapshots`, `shadow_dir`, `web_evidence` evidence rows + `known_at_time`, `daily_facts` write helpers, `telegram_notifier.is_quiet_hours_brussels` and its send/flush, `voice_lists.initial_batch`, `discovery.ok_values_by_day`, `_gather`.
2. D5-11 refactor + tests (a backfilled point does not count for the gate in either path; mindshare and discovery agree on ok states for a fixture).
3. D5-10 list cards + tests (YouTube initial batch builds, validates, fits a card; Farcaster refused while seed empty; seed file is the committed one).
4. Labels + clean days (D5-2, D5-3) + T-19 tests (missing close -> missing; delisted coin counted per horizon; backfilled input -> not clean).
5. Folds + stats (D5-4): golden tests V-11 (expected max of M normals: 1.9798 at M 24, 2.5306 at M 100), V-14 ((H-1)/H), V-16 (embargo 7 up to T 700, 10 at T 1000), V-13 (lambda ratios 0.447/0.683/0.966/1.414 at 180 days).
6. Objective + gates (D5-4) + T-22 synthetic worlds: pure noise never yields `suggestion` over 24 cells; a planted lead does; short data gives `diagnostics-only`; caps and 5-point quarterly move.
7. Leakage canary (D5-5) + T-20.
8. Trial register (D5-6) + T-21 (edit, deletion, torn tail detected; never pruned).
9. Runner + launcher step + report file (D5-7); deploy-shape test pins order; runner test through `refresh_attention.main` with a fixture store; Sunday rule and `--force`.
10. Telegram note (D5-8) + T-23: live config files unchanged after a passing run; exactly one note; quiet-hours hold; word guard.
11. Route + web read-out (D5-9) + vitest + router contract.
12. Guards (`test_p5_guards.py`): no writes outside the calibration folder, no verdict words, no network in the package, register never pruned.
13. Docs: all-tests.md, context-changelog.md, REPORT (11 headings) incl. owner steps: approve the YouTube initial card in Telegram when the YouTube key and terms row are done; first calibration read-out after 18-01-27.
14. Full suites once; push; open PR; stop at review.

## Files allowed
New: `api/analytics/attention/calibration/**`, tests for it, `api/tests/tooling_guards/test_p5_guards.py`, `web/components/narrative/CalibrationReadout.tsx` + test. Edit: `api/analytics/attention/{discovery,mindshare_v2}.py`, `api/data/attention/voice_lists.py`, `api/data/attention/list_seeds/youtube_channels.seed.json` (already set by the planner; do not change ids), `api/models/discovery.py`, `api/routers/discovery.py`, `api/scripts/refresh_attention.py`, `deploy/run-attention-refresh.ps1`, related tests (pin moves named above only), `web/components/narrative/DiscoveryTab.tsx`, `web/lib/{api/discovery.ts,types/discovery.ts}`, process docs. Forbidden: `api/data/discovery.json`, `api/data/discovery_v4.json`, `api/data/discovery_shadow/*`, `sources.json`, `budget_shares.json`, collectors, `CLAUDE.md`/`AGENTS.md`.

## Acceptance map
AC-13 steps 4, 7, 8; AC-14 steps 5, 6; AC-15 steps 10, 11; AC-20 step 11; carry-overs steps 2, 3.
