# Phase Report: narrative-zero-cost-pipeline-p1b

## 1. Task ID
`narrative-zero-cost-pipeline-p1b` (P1b: keyless voice sources — Telegram public channel previews & `news_gov` RSS/Discourse/HN, collect and register only; no scoring change, no `discovery.json` edit)

## 2. Outcome
`partial` (WP6 complete)

## 3. Summary
- Cloned `claude/narrative-p1b-voices` into fresh workspace `C:\Users\jamir\Documents\my_site-narrative-p1b` with `core.autocrlf=input` and merged `origin/main` (`f321b62c`, PR #300 P1a + PR #301 pytest-xdist merged) cleanly at `7acd2477`.
- Verified all Touchpoints anchors and LISTS r2 companion file.
- Owner answers `OQ-P1b-1`..`OQ-P1b-3` ("all accepted": night slot, switch-on bars, terms through list cards) recorded on branch (`6c34846d`).
- P-02 and P-11 probes not run yet (shipped defaults: `TELEGRAM_PAGE_CAP = 5`, `FEED_MAX_BYTES = 4_000_000`, `DISCOURSE_PAGE_CAP = 2`, `HN_WINDOW_CAP = 8`).

## 4. Files changed
- **WP0 (steps 1–9):**
  - `process/features/narrative-mindshare/active/narrative-zero-cost-pipeline_08-12-26/narrative-zero-cost-pipeline-p1b_{VALIDATE-CONTRACT,REPORT,PLAN}_15-12-26.md`
  - `process/features/narrative-mindshare/active/narrative-zero-cost-pipeline_08-12-26/{p02_telegram_probe.py,p11_news_probe.py}` (new)
  - `api/data/attention/list_seeds/{telegram_channels,news_feeds,discourse_forums}.seed.json` (new, verbatim from LISTS r2)
  - `api/tests/p1b_support.py` (new), `api/tests/data/attention/fixtures/p1b/*` (14 synthetic sentinel fixtures)
  - `api/data/attention/enrichment_probe.py` (`GATE_REFUSED`, `coingecko-coin-detail` gate with no fallback), `api/scripts/refresh_attention.py` (`_run_enrichment` gate token, `_run_close_archive` uses `_universe_counts()`), `api/data/attention/dex_contracts.py` (remove unused `timezone`), `api/data/attention/dex_activity.py` (`mode=llm_onboarding_settings.current()[0].mode`)
  - `api/tests/data/attention/{test_enrichment_probe_gate,test_p1b_hygiene,test_p1b_probe_scripts}.py` (new), `api/tests/scripts/test_refresh_attention_close_archive_snapshot.py` (new)
- **WP1 (steps 10–18):**
  - `api/data/attention/{source_catalog,registry,web_evidence,llm_onboarding_overlay}.py`, `api/data/pair_trading/{sources,budget_shares}.json`, `api/data/dataset_registry.py`, `api/scripts/social_gate.py`
  - New tests: `api/tests/data/attention/{test_p1b_registration,test_p1b_extra_keys,test_voice_list_overlays}.py`, `api/tests/pair_trading/{test_p1b_source_rows,test_p1b_budget_rows}.py`, `api/tests/data/test_p1b_dataset_specs.py`, `api/tests/scripts/test_p1b_source_gate.py`
  - Pin moves: `api/tests/data/attention/{test_p1a_registration,test_store_specs,test_llm_onboarding_files,test_llm_onboarding_apply}.py`, `api/tests/pair_trading/test_budget.py`, `api/tests/data/test_p1a_dataset_specs.py`
- **WP2 (steps 19–25):**
  - `api/data/attention/{tg_parse,news_parse,voice_day}.py` (pure stdlib parsers + syndication dedupe & day aggregator)
  - `api/tests/data/attention/{test_tg_parse,test_news_parse,test_voice_day}.py` (new), `api/tests/tooling_guards/test_pc_collector_guards.py` (`PURE_MODULES`)
  - Fixed `api/tests/data/attention/fixtures/p1b/{tg_page_drift,tg_page_empty}.html` (swapped wrapper presence)
- **WP3 (steps 26–31):**
  - `api/data/attention/{tg_fetch,news_fetch,voice_commit}.py` (keyless fetchers + `BoundedClient` + `FeedPacer` + completeness/median/bad-streak/forwards)
  - `api/tests/data/attention/{test_tg_fetch,test_news_fetch,test_voice_commit}.py` (new), `api/tests/p1b_support.py` (`FakeClock.__call__`)
- **WP5 step 38 + WP4 (steps 38, 32–37):**
  - `api/data/attention/llm_onboarding_store.py` (`channel-list`, `feed-list` in `KINDS` & `batch_id` mapping)
  - `api/data/attention/{voice_lists,telegram_channels,news_gov}.py` (new)
  - `api/tests/data/attention/{test_voice_lists,test_telegram_channels_run,test_news_gov_run,test_p1b_privacy_and_ledger}.py` (new)
- **WP5 (steps 39–42):**
  - `api/data/attention/{llm_onboarding_telegram,llm_onboarding_run}.py` (`channel-list`/`feed-list` render, `CardTooLargeError`, `kp` kind-pick callback, `LIST_REASONS` `wl/tm/dp/xk/ot`, live-only apply + narrowed shadow)
  - `api/scripts/propose_list_change.py` (new, `--initial telegram|news|both` only)
  - `api/tests/data/attention/test_voice_list_cards.py` (new), `api/tests/scripts/test_propose_list_change.py` (new), `api/tests/data/attention/test_voice_lists.py` (extended with Step 42 auto-proposal tests)
- **WP6 (steps 43–48):**
  - `api/scripts/refresh_attention.py` (`_run_telegram_channels`, `_run_news_gov` in `RUNNERS`, `ONBOARDING_STEPS`, `NO_COINGECKO_STEPS`)
  - `deploy/run-attention-voices.ps1` (new, LF-only, gated, lock file), `deploy/register-attention-voices-tasks.ps1` (new, LF-only, 1 task with 2 UTC triggers `00:30Z` & `04:30Z`)
  - `api/analytics/attention/sources.py` (2 additive helper rows: `telegram_channels`, `news_gov`)
  - New tests: `api/tests/scripts/test_refresh_attention_p1b.py`, `api/tests/deploy/{test_attention_voices_deploy_shape,test_register_attention_voices_tasks_shape}.py`, `api/tests/analytics/attention/test_sources_p1b.py`
  - Pin moves: `api/tests/scripts/test_refresh_attention.py`, `api/tests/analytics/attention/{test_sources,test_sources_p1a}.py`

## 5. Commits
- Branch: `claude/narrative-p1b-voices`
- `7acd2477` — Merge `origin/main` (`f321b62c`) into `claude/narrative-p1b-voices` (`6c34846d`)
- `807dc843` — P1b WP0: foundation, carry-overs (WP0a/b/c), seeds, fixtures, owner probes
- `ff3f378c` — P1b WP1: registration, extra keys, voice list overlays, source/budget rows, dataset specs, source gate (Draft PR #303 opened)
- `1a18f5ec` — P1b WP2: pure tg_parse, news_parse, voice_day + PURE_MODULES guards
- `42fa524d` — P1b WP3: tg_fetch, news_fetch, voice_commit
- `57a5769e` — P1b WP4 + step 38: voice_lists, telegram_channels, news_gov, privacy & ledger tests
- `292ed5f2` — P1b WP5: list batch cards, kp kind pick, propose_list_change script, auto-proposal tests

## 6. Tests run
| Command | Result | UTC Timestamp | Commit SHA |
|---|---|---|---|
| WP0 gate (`test_enrichment_probe_gate`, `test_enrichment_probe`, `test_dex_contracts`, `test_refresh_attention_close_archive_snapshot`, `test_refresh_attention_close_archive`, `test_close_fetch`, `test_p1b_hygiene`, `test_dex_contracts_card`, `test_dex_activity_run`, `test_p1b_probe_scripts`, `$PARITY`) | `all passed` (`32 passed` after 1 mock-dict fix; base main PR #300 `f321b62c`) | 2026-12-15T07:37:30Z | `807dc843` |
| WP1 gate (7 new WP1 test files + 6 pin-moved test files + `$PARITY`) | `174 passed` (after fixing `V3_SOURCES` set order & `StoreSpec.name` in `test_p1b_registration.py`) | 2026-12-15T07:43:30Z | `ff3f378c` |
| WP2 gate (`test_pc_collector_guards`, `test_tg_parse`, `test_news_parse`, `test_voice_day`, `$PARITY`) | `100 passed` | 2026-12-15T07:49:32Z | `1a18f5ec` |
| WP3 gate (`test_voice_commit`, `test_tg_fetch`, `test_news_fetch`, `$PARITY`) | `81 passed` | 2026-12-15T07:56:35Z | `42fa524d` |
| Step 38 + WP4 gate (`test_voice_lists`, `test_llm_onboarding_store`, `test_telegram_channels_run`, `test_news_gov_run`, `test_p1b_privacy_and_ledger`, `test_voice_day`, `$PARITY`) | `34 + 32 + 14 + 6 + 10 = 96 passed` | 2026-12-15T08:07:29Z | `57a5769e` |
| WP5 gate (`test_voice_lists`, `test_voice_list_cards`, `test_propose_list_change`, `test_dex_contracts_card`, `test_llm_onboarding_{store,telegram,apply}`) | `55 + 61 = 116 passed` | 2026-12-15T08:14:30Z | `292ed5f2` |
| WP6 gate (`test_refresh_attention_{p1b,p1a,}`, `test_p1b_source_gate`, `test_attention_voices_deploy_shape`, `test_register_attention_voices_tasks_shape`, `test_sources_{p1b,p1a,}`, `$PARITY`) | `186 passed` | 2026-12-15T08:21:39Z | working tree |

## 7. Tests NOT run
- Owner-only live probes `p02_telegram_probe.py` and `p11_news_probe.py`: never run by agents or CI.
- WP7 (steps 49–58): in progress.

## 8. Deviations
- None yet.

## 9. Blockers
- None.

## 10. Follow-up
- Complete WP0–WP7 (steps 1–58 in order 1–31, 38, 32–37, 39–58).

## 11. Context cost
- Files loaded: `AGENTS.md`, `narrative-zero-cost-pipeline-p1b_REF_15-12-26.md`, `narrative-zero-cost-pipeline-p1b_PLAN_15-12-26.md` (Overview, Goals, Owner pins, Architecture Notes, Decisions, WP0, Phase Completion Rules, AC, Touchpoints, Public Contracts, Blast Radius, Goal Block, Resume/Handoff), `narrative-zero-cost-pipeline-p1b_LISTS_15-12-26.md`.
- Tools used: `read_file`, `write_file`, `edit_file`, `run_command`, `manage_task`.
