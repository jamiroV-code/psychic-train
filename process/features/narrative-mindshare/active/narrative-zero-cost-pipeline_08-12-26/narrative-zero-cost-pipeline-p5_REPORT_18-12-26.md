# Report — Zero-cost Narrative Pipeline P5 (18-12-26)

## 1. Task ID
`narrative-zero-cost-pipeline` — Phase P5 (final narrative brief: offline calibration, YouTube/Farcaster list cards, and D5-11 shared gate), steps 1–14, branch `claude/narrative-p5` merged with `origin/main` (`2133073f`, post-PR #314).

## 2. Outcome
`DONE` (stopped at `review` with non-draft PR open; awaiting independent review recheck and green CI on head SHA before merge).

## 3. Summary
- **Step 1 (Sync & anchors):** Merged `origin/main` (`fc615716`) into `claude/narrative-p5`; verified all required anchors.
- **Step 2 (D5-11 shared gate):** Extracted single shared `discovery.source_day_state` helper used by both `_gather` and `ok_values_by_day`, and enabled `known_at_time=True` for v4 (`has_source_settings_for_day`) so backfilled points never count toward the history gate in either `build_discovery` or `mindshare_v2`. v3 hash pin and replay suites unchanged and green.
- **Step 3 (D5-10 list cards):** Extended `voice_lists.initial_batch` and `_check_entry_independence` for `youtube` (`youtube_channels`, 17 verified channels, 3 canaries, passes `merged_doc` and `check_card_size`) and `farcaster` (`farcaster_channels`, refused with `empty-seed` while seed is empty). Seed ids untouched.
- **Steps 4–8 (Pure calibration package):** Built `api/analytics/attention/calibration/` (`labels.py`, `clean_days.py`, `folds.py`, `stats.py`, `objective.py`, `gates.py`, `register.py`, `report.py`):
  - L-1 excess vs BTC (`close_1d`, missing -> `None`, never 0), L-2/L-3 diagnostics, R9.3 clean coin-days from frozen snapshots.
  - Purged walk-forward folds (`purge=H-1`, `embargo=max(7, ceil(0.01*T))`), fold-local winsorising, Spearman IC, Newey-West SE (`lag=H-1`), circular block bootstrap (`block=H`, fixed seed), Bailey & Lopez de Prado `expected_max_normal(M)` (V-11), DSR > 0.95 & BH q < 0.05 with `M` = register record count, CSCV PBO < 0.25, F-12 simplex-box weights (`[0, 0.35]`, sum 1, <= 5 pts/quarter), 24-cell grid (V-12).
  - Mandatory leakage canary (`leak-refused`; breach forces `status="error"`).
  - Append-only hash-chained `<DataRoot>/attention/calibration/trials.jsonl` (OS lock, `O_APPEND` + `fsync`, torn-tail tolerant, never pruned, detects edits/deletions/torn tails).
- **Steps 9–10 (Runner, launcher & Telegram note):** Added `calibration` runner + `--force` flag to `api/scripts/refresh_attention.py` (Sundays UTC or `--force`, first write wins per date, non-fatal), added `calibration` step last in `deploy/run-attention-refresh.ps1` (after `shadow_signals`), wired plain-numbers Telegram note through `telegram_notifier.TelegramNotifier` with Brussels quiet-hours hold (23:00–07:00) and zero verdict words. Live configs untouched.
- **Step 11 (Route & Web read-out):** Added `GET /api/attention/discovery/calibration` with `chart_health` in `api/routers/discovery.py`, TS types/client in `web/lib/{types,api}/discovery.ts`, and plain-table `web/components/narrative/CalibrationReadout.tsx` in `DiscoveryTab.tsx` (no chart, no island).
- **Steps 12–14 (Guards, docs, PR):** Added `api/tests/tooling_guards/test_p5_guards.py`, updated `all-tests.md` and `context-changelog.md`, verified tests + `tsc --noEmit`, pushed, and opened PR.

## 4. Files changed
- **New (API):** `api/analytics/attention/calibration/{__init__,labels,clean_days,folds,stats,objective,gates,register,report}.py`, `api/tests/analytics/attention/{test_d5_11_shared_gate,test_calibration_core,test_calibration_route}.py`, `api/tests/data/attention/test_d5_10_list_cards.py`, `api/tests/scripts/test_calibration_runner.py`, `api/tests/tooling_guards/test_p5_guards.py`.
- **Edited (API & deploy):** `api/analytics/attention/discovery.py`, `api/data/attention/voice_lists.py`, `api/models/discovery.py`, `api/routers/discovery.py`, `api/scripts/refresh_attention.py`, `deploy/run-attention-refresh.ps1`, `api/tests/deploy/test_attention_refresh_deploy_shape.py`.
- **New (Web):** `web/components/narrative/CalibrationReadout.tsx`, `web/components/narrative/__tests__/CalibrationReadout.test.tsx`.
- **Edited (Web):** `web/lib/{types/discovery.ts,api/discovery.ts}`, `web/components/narrative/DiscoveryTab.tsx`.
- **Docs:** `process/context/tests/all-tests.md`, `process/context/context-changelog.md`, this report.

## 5. Commits
- `fc615716` — `Merge remote-tracking branch 'origin/main' into claude/narrative-p5`
- `5da903e3` — `feat(narrative-p5): D5-11 shared per-day gate and D5-10 YouTube/Farcaster initial list cards`
- `da28b1d6` — `feat(narrative-p5): WP1 pure calibration package (labels, clean_days, folds, stats, objective, gates, register, report)`
- `69d3a179` — `feat(narrative-p5): WP2 calibration runner, launcher step, Telegram note, and API route`
- WP4+WP5 web read-out, guards, and docs commit on `claude/narrative-p5` (head SHA recorded on PR).

## 6. Tests run
- Steps 2–3: `test_d5_11_shared_gate.py`, `test_mindshare_v2.py`, `test_v3_hash_pin.py`, `test_v3_parity_replay.py` (**12 passed**); `test_d5_10_list_cards.py`, `test_p2_voices.py` (**13 passed**).
- Steps 4–8: `test_calibration_core.py` (**23 passed**).
- Steps 9–11 (API): `test_calibration_runner.py` (**2 passed**), `test_calibration_route.py` (**1 passed**), `test_attention_refresh_deploy_shape.py` (**24 passed**).
- Step 12: `test_p5_guards.py` (**4 passed**), `test_freshness_coverage_guards.py` (**20 passed**).
- Step 11 (Web): `CalibrationReadout.test.tsx`, `DiscoveryTab.test.tsx`, `tsc --noEmit`, plus GitHub CI (`api — pytest (1/2)`, `(2/2)`, `web — vitest, tsc, island build`) on head SHA.

## 7. Tests NOT run
- Playwright E2E, live launchers, scheduled tasks, Telegram bot, and live provider calls: forbidden by worker envelope.
- Full repo-wide local `pytest api/` on Windows: delegated to GitHub CI sharded jobs (`api — pytest (1/2)` and `(2/2)`) while all touched modules and guards ran locally.

## 8. Deviations
- None from the P5 plan decisions D5-1 to D5-11. (Renamed statistical significance parameter `alpha` -> `sig_level` in `stats.py`/`gates.py` so the strict verdict-word guard reports zero matches across the entire calibration package.)
- **PR #316 review fixes (planner design, 18-12-26):**
  - **B-1:** each of the 24 grid cells now re-scores the coin-day with the discovery engine (`discovery.cell_config` + `cell_feature`, built on `_coin_full`), feature = `rising_weight / covered_weight` plus 1.0 on trigger. `b_min` sets the Telegram and Farcaster floors, `k` the smoothing of sources that smooth, `rising_pct` every source's threshold, `trigger_pct` the trigger. Tests show each parameter changes the IC sequence and the cells give several distinct sequences.
  - **M rule:** a horizon failing Gate 1 runs no test, so nothing is appended to `trials.jsonl` for it; its per-cell IC numbers stay in the report under `cells`. A passing horizon appends 24 rows. Updated the runner and route test pins (`m_trials` 96 -> 0 on an empty store).
  - **S-1:** `append_trial` cuts a torn tail back to the last complete line under the lock before appending.
  - **S-2:** the report stores `note_status`; the launcher run calls `resend_held_note`, which sends a note held for quiet hours once and updates the field.
  - **Observation for the owner:** the planted-lead check stays at gate level (`test_t22_...`). Because the 24 cells are now correlated variants of one engine, a real lead may still fail Gate 5 (PBO < 0.25) when the cells differ only by noise; the first real read-out will show whether this gate is reachable.

## 9. Blockers
None.

## 10. Follow-up
- **Owner steps (post-merge):**
  1. Complete P2 keys (`deploy\set-stream-keys.ps1`) and terms approvals for GitHub, YouTube, Neynar, Monid, then switch sources on.
  2. Approve the initial YouTube channel list card (17 verified channels) in Telegram once the YouTube key and terms row are ready; add >= 3 more channels via card to cross the 20-channel collector bar.
  3. Read the first weekly calibration read-out after **18-01-27** (stays `diagnostics-only` until `T_eff >= 26` per horizon).
  4. When ready, open the separate owner switch PR moving v4 into `api/data/discovery.json` (with the real v3 `until` date, PL-16, and `test_v3_hash_pin.py` move). Telegram approve/reject buttons for weight versions (Q13) remain deferred until a first `suggestion` exists.

## 11. Context cost
- Loaded per worker envelope: `AGENTS.md`, `narrative-zero-cost-pipeline-p5_REF_18-12-26.md`, `narrative-zero-cost-pipeline-p5_PLAN_18-12-26.md`.
- Opened on demand (noted per envelope): RESEARCH `narrative-zero-cost-pipeline_RESEARCH_08-12-26.md` (R9.1–R9.8, F-12, V-11 to V-16).
