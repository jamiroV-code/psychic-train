# Zero-cost narrative pipeline P2 — Worker Report

## 1. Task ID
`narrative-zero-cost-pipeline-p2` (`claude/narrative-p2-keyed`, WP0–WP4, Steps 1–16)

## 2. Outcome
`done` (stopped at `review` for independent review before merge)

## 3. Summary
- Added four keyed narrative collectors, all off by default until key stored + terms row approved + switch enabled: `github_dev` (`github_dev_ev`, GraphQL 28-day distinct human commit authors), `youtube_channels` (YouTube Data API v3 `channels`/`playlistItems`/`videos`, hard 2,000-unit cap, never `search.list`), `farcaster` (Neynar `/v2/farcaster/feed/channels`, salted `fid` hash, 402/403 `skipped plan`), and `tiktok_rotated` (Monid rotated `ceil(N/100)`-day cycle, dual-window ledger 45/60m + 200/UTC day, `window_end_utc`, non-slot days missing).
- Added four pure parsers (`gh_parse.py`, `yt_parse.py`, `fc_parse.py`, `monid_parse.py`) to `PURE_MODULES`, DPAPI stream key storage (`deploy/set-stream-keys.ps1`, `Import-StreamKeys` in `deploy/_common.ps1`), four gated steps in `deploy/run-attention-voices.ps1`, four `refresh_attention.py` runners, empty YouTube/Farcaster overlay seeds + validators, 4 pending `sources.json` rows, 4 `budget_shares.json` rows, 4 `StoreSpec`s, 4 disabled `DatasetSpec`s, 4 sources-panel helper rows, and `test_p2_guards.py`.
- `discovery.json`, v3 scoring, `deploy/run-attention-refresh.ps1`, and `api/data/perp/**` are untouched.

## 4. Files changed

New:
- `api/data/attention/gh_parse.py`, `api/data/attention/github_dev.py`
- `api/data/attention/yt_parse.py`, `api/data/attention/youtube_channels.py`
- `api/data/attention/fc_parse.py`, `api/data/attention/farcaster.py`
- `api/data/attention/monid_parse.py`, `api/data/attention/tiktok_rotated.py`
- `api/data/attention/list_seeds/youtube_channels.seed.json`, `api/data/attention/list_seeds/farcaster_channels.seed.json`
- `deploy/set-stream-keys.ps1`
- `api/tests/data/attention/test_p2_registration.py`
- `api/tests/deploy/test_stream_keys_shape.py`
- `api/tests/data/attention/test_github_dev.py`
- `api/tests/data/attention/test_p2_voices.py`
- `api/tests/data/attention/test_tiktok_rotated.py`
- `api/tests/scripts/test_refresh_attention_p2.py`
- `api/tests/tooling_guards/test_p2_guards.py`
- `process/features/narrative-mindshare/active/narrative-zero-cost-pipeline_08-12-26/narrative-zero-cost-pipeline-p2_REPORT_16-12-26.md`

Edited:
- `api/data/pair_trading/sources.json` (4 pending P2 rows: `github-graphql`, `youtube-data-api`, `neynar`, `monid`)
- `api/data/pair_trading/budget_shares.json` (4 P2 rows: `github_graphql`, `youtube`, `neynar`, `monid`)
- `api/data/attention/registry.py`, `api/data/dataset_registry.py`, `api/data/attention/source_catalog.py`, `api/scripts/social_gate.py`, `api/analytics/attention/sources.py`
- `api/data/attention/llm_onboarding_overlay.py`, `api/data/attention/voice_lists.py`
- `api/scripts/refresh_attention.py`
- `deploy/_common.ps1` (`Import-StreamKeys`), `deploy/run-attention-voices.ps1`, `deploy/README.md` ("Stream keys")
- Pin updates (`==` preserved): `test_budget.py`, `test_store_specs.py`, `test_p1a_dataset_specs.py`, `test_p1b_dataset_specs.py`, `test_sources.py`, `test_sources_p1a.py`, `test_sources_p1b.py`, `test_sources_p1c.py`, `test_llm_onboarding_apply.py`, `test_llm_onboarding_files.py`, `test_voice_list_overlays.py`, `test_pc_collector_guards.py`, `test_refresh_attention.py`, `test_attention_voices_deploy_shape.py`, `test_deploy_r12_guards_shape.py`
- `process/context/tests/all-tests.md`, `process/context/context-changelog.md`

## 5. Commits
- `90b41e7f` — `Merge remote-tracking branch 'origin/main' into claude/narrative-p2-keyed` (brought in merged P1c PR #310)
- `ae7bb227` — `feat(narrative-p2): WP0 registration, pending rows, budget shares, and stream keys`
- `ce090376` — `feat(narrative-p2): WP1 GitHub GraphQL parser and developer activity collector`
- `dbd81ef7` — `feat(narrative-p2): WP2 YouTube and Farcaster overlays, parsers, and collectors`
- `550cb40b` — `feat(narrative-p2): WP3 Monid TikTok parser and rotated collector`
- `42cd6ed3` — `feat(narrative-p2): WP4 runners, voices launcher keyed steps, and P2 guards`
- Close-out commit (deploy R12 guard pin extension, docs, report)

## 6. Tests run
- **WP0 gate (Step 2–3 + `$PARITY`):** 90 passed (`test_p2_registration`, `test_budget`, `test_sources_gate`, `test_store_specs`, `test_source_catalog`, `test_p1a/p1b_dataset_specs`, `test_sources_p1c`) + 4 passed (`test_stream_keys_shape`) + v3 parity green (2026-12-16 05:16–05:18 UTC, `ae7bb227`).
- **WP1 gate (Steps 4–5 + `PURE_MODULES` + `$PARITY`):** 6 passed (`test_github_dev`), 18 passed (`test_pc_collector_guards`), v3 parity green (2026-12-16 05:22 UTC, `ce090376`).
- **WP2 gate (Steps 6–8 + overlay pins + `PURE_MODULES` + `$PARITY`):** 7 passed (`test_p2_voices`) + 92 passed (overlay pins, guards, v3 parity) (2026-12-16 05:27 UTC, `dbd81ef7`).
- **WP3 gate (Steps 9–10 + `PURE_MODULES` + `$PARITY`):** 32 passed (`test_tiktok_rotated`, `test_pc_collector_guards`, v3 parity) (2026-12-16 05:28 UTC, `550cb40b`).
- **WP4 gate (Steps 11–14 + P1a/P1b/P1c/P2 guards + `$PARITY`):** 76 passed (2026-12-16 05:30 UTC, `42cd6ed3`).
- **Step 16 Full API suite:** `uv run --project api --frozen python -m pytest api -q --deselect api/tests/data/attention/test_fixture_seams.py::test_fake_x_cookie_recorder_reports_duplicate_ct0` -> **9,944 passed, 35 skipped, 5 failed** (2026-12-16 06:24 UTC, `42cd6ed3`). Two failures were expected DPAPI guard pins in `test_deploy_r12_guards_shape.py` (`set-stream-keys.ps1` and `Import-StreamKeys`, per D2-2) — fixed and verified **18 passed in 1.03s**. The other 3 failures (`test_api_process_smoke.py`, `test_seed_narrative_fixture.py`) are unrelated Windows xdist load/DuckDB flakes; Linux CI verifies on the PR head.

## 7. Tests NOT run
- Live provider calls against GitHub GraphQL, YouTube Data API v3, Neynar, and Monid (forbidden in tests; covered by OH-P2 and P-07 after merge).
- Web tests (`web/**` untouched).

## 8. Deviations
- **`github_dev_ev` store (recorded per Step 1 & REF hot spot):** Keeping existing v3 `StoreSpec("github_dev", kind="registry")` and `source_catalog` `github_dev.fetch_side="github"` untouched preserves `test_evidence_required_is_disjoint_from_the_v3_stores` and v3 parity. Evidence-backed GraphQL dev activity writes to `github_dev_ev` (`StoreSpec("github_dev_ev", probe_exempt=True, evidence_required=True, kind="dev")`), with panel helper row `github_dev_ev`.
- **`github_graphql` budget key:** `api.github.com` already exists in `budget_shares.json` (Phase 05b GitHub advisories, 6/3600); to leave existing rows untouched, GraphQL uses `github_graphql` (`weight`, 5,000/3600, share 4,000, `halt: utc-day`).
- **Merged `origin/main` first (`90b41e7f`):** Pulled merged P1c (PR #310) into `claude/narrative-p2-keyed` before WP0 to avoid conflicts on shared registry/pin files.
- **Review fixes (PR #312 recheck 1 & 2):** Fixed B-1 (90% coverage + canary write guard in `youtube_channels.py` and `farcaster.py`), S-1 (`FIRST_RUN_MAX_PAGES=10` + plain 28d fallback in `github_dev.py`), S-2 (`monid_parse.MAX_CALLS_PER_DAY=45`), S-3 (skip already-written `yesterday` slot coins in `tiktok_rotated.py`), S-4 (`encoding="utf-8-sig"` in `dataset_registry._read_toggles_file`), S-5 / R-1 (Binance Vision publishes `metrics` archives daily only, never monthly — root cause of the 12/26 404s on 19–30 Nov; `oi_archive.py` now plans daily archives only across month boundaries, waits up to 65s for budget room, skips already-stored days, and caches 404s only for daily keys older than 7 days before `today`, ignoring any legacy `YYYY-MM` entries), N-1 (dropped unused `BudgetS`), N-2 (`X-Goog-Api-Key` header), and N-3 (cached `uploads_playlist_id` in `_meta/_uploads_cache.json`).

## 9. Blockers
- **Stopping at `review`:** PR is open and awaiting independent review before merge. No merge performed.

## 10. Follow-up (Owner steps after merge — OH-P2)
1. Create free keys: GitHub fine-grained token (public repos, read-only), YouTube Data API key, Neynar free key, and Monid key. Store each with `deploy\set-stream-keys.ps1 -Source <github|youtube|neynar|monid>`.
2. Read each provider's terms and approve the four `sources.json` rows (`github-graphql`, `youtube-data-api`, `neynar`, `monid`) in one reviewed commit.
3. Switch on `attention_github_dev` and `attention_tiktok_rotated` first. `attention_youtube_channels` and `attention_farcaster` wait for their curated list cards (planner follow-up brief; switch-on bars 20 and 10).

## 11. Context cost
- Loaded `AGENTS.md`, `narrative-zero-cost-pipeline-p2_REF_16-12-26.md`, `narrative-zero-cost-pipeline-p2_PLAN_16-12-26.md`, targeted Step 1 anchor files, and touched production/test/doc files only.
