# Phase Report: narrative-zero-cost-pipeline-p1b

## 1. Task ID
`narrative-zero-cost-pipeline-p1b` (P1b: keyless voice sources — Telegram public channel previews `telegram_channels` & `news_gov` RSS/newsletters/Discourse/Hacker News; collect and register only; no scoring change, no `discovery.json` edit)

## 2. Outcome
`review` (WP0–WP7 complete, steps 1–56 executed; PR #303 marked ready for independent review)

## 3. Summary
- Built P1b keyless voice sources on branch `claude/narrative-p1b-voices` (PR #303) based on `origin/main` (`f321b62c`, PR #300 P1a + PR #301 `pytest-xdist` merged) in isolated workspace `C:\Users\jamir\Documents\my_site-narrative-p1b`.
- Completed WP0 carry-overs (`enrichment_probe` strict `coingecko-coin-detail` gate, `_run_close_archive` `_universe_counts()`, `dex_contracts` unused import, `dex_activity` live bot mode), verbatim LISTS r2 seed files, synthetic sentinel fixtures, and owner-only probes (`p02_telegram_probe.py`, `p11_news_probe.py`).
- Registered 2 `evidence_required` voice stores (`telegram_channels`, `news_gov`), 4 pending `sources.json` rows (`telegram-preview`, `news-feeds`, `discourse-forums`, `hn-algolia`), 4 budget ledger rows (`telegram_preview`, `news_feeds`, `discourse`, `hn_algolia`), 2 disabled `DatasetSpec` rows (`attention_telegram_channels`, `attention_news_gov`), 2 curated list overlays (`telegram_channels.json`, `news_sources.json`), and 2 additive `helper` rows in `api/analytics/attention/sources.py`.
- Implemented stdlib-only pure parsers (`tg_parse.py` via `html.parser`, `news_parse.py` via `xml.parsers.expat` only), bounded syndication dedupe + day aggregation (`voice_day.py`), keyless fetchers (`tg_fetch.py`, `news_fetch.py` with `BoundedClient` & `FeedPacer`), completeness & forward-tally helpers (`voice_commit.py`), curated list & auto-proposal builders (`voice_lists.py`), collectors (`telegram_channels.py`, `news_gov.py`), Telegram batch cards (`channel-list`, `feed-list`, `kp` kind pick, `wl/tm/dp/xk/ot` reasons, live-only apply), one-time seeding script (`propose_list_change.py`), and night launcher + UTC scheduled task (`deploy/run-attention-voices.ps1`, `deploy/register-attention-voices-tasks.ps1`).
- Recorded SPEC amendment `A-P1b-1` (AC-4, FR-11, B16), updated `all-context.md`, `all-tests.md`, `context-changelog.md`, and verified v3 parity (`$PARITY`), tooling guards, and forbidden-file invariants (`discovery.json`, `pyproject.toml`, `uv.lock`, `web/`, `CLAUDE.md`, `AGENTS.md` untouched).
- **Quant sync close-out (Step 52):** Store names (`telegram_channels`, `news_gov`), `_meta/_completeness/<day>.json`, `_meta/_forwarded/<day>.json`, no perp cache touch, and no SQLite/DuckDB connections match Architecture Notes unchanged.
- **Expected yield (D-8):** ~5–6 written days/week per source under the 90% effective-list coverage rule + 00:30/04:30 UTC retry + 06:30 UTC late-start guard.

## 4. Files changed
- **WP0 (steps 1–9):** `process/features/narrative-mindshare/active/narrative-zero-cost-pipeline_08-12-26/{narrative-zero-cost-pipeline-p1b_VALIDATE-CONTRACT_15-12-26.md,narrative-zero-cost-pipeline-p1b_REPORT_15-12-26.md,narrative-zero-cost-pipeline-p1b_PLAN_15-12-26.md,p02_telegram_probe.py,p11_news_probe.py}`; `api/data/attention/list_seeds/{telegram_channels,news_feeds,discourse_forums}.seed.json`; `api/tests/p1b_support.py`; `api/tests/data/attention/fixtures/p1b/*`; `api/data/attention/{enrichment_probe,dex_contracts,dex_activity}.py`; `api/scripts/refresh_attention.py`; `api/tests/data/attention/{test_enrichment_probe_gate,test_p1b_hygiene,test_p1b_probe_scripts}.py`; `api/tests/scripts/test_refresh_attention_close_archive_snapshot.py`.
- **WP1 (steps 10–18):** `api/data/attention/{source_catalog,registry,web_evidence,llm_onboarding_overlay}.py`; `api/data/pair_trading/{sources,budget_shares}.json`; `api/data/dataset_registry.py`; `api/scripts/social_gate.py`; new tests `api/tests/data/attention/{test_p1b_registration,test_p1b_extra_keys,test_voice_list_overlays}.py`, `api/tests/pair_trading/{test_p1b_source_rows,test_p1b_budget_rows}.py`, `api/tests/data/test_p1b_dataset_specs.py`, `api/tests/scripts/test_p1b_source_gate.py`; pin moves `api/tests/data/attention/{test_p1a_registration,test_store_specs,test_llm_onboarding_files,test_llm_onboarding_apply}.py`, `api/tests/pair_trading/test_budget.py`, `api/tests/data/test_p1a_dataset_specs.py`.
- **WP2 (steps 19–25):** `api/data/attention/{tg_parse,news_parse,voice_day}.py`; `api/tests/data/attention/{test_tg_parse,test_news_parse,test_voice_day}.py`; `api/tests/tooling_guards/test_pc_collector_guards.py` (`PURE_MODULES`).
- **WP3 (steps 26–31):** `api/data/attention/{tg_fetch,news_fetch,voice_commit}.py`; `api/tests/data/attention/{test_tg_fetch,test_news_fetch,test_voice_commit}.py`.
- **WP4 + WP5 (steps 38, 32–37, 39–42):** `api/data/attention/{llm_onboarding_store,voice_lists,telegram_channels,news_gov,llm_onboarding_telegram,llm_onboarding_run}.py`; `api/scripts/propose_list_change.py`; `api/tests/data/attention/{test_voice_lists,test_telegram_channels_run,test_news_gov_run,test_p1b_privacy_and_ledger,test_voice_list_cards}.py`; `api/tests/scripts/test_propose_list_change.py`.
- **WP6 (steps 43–48):** `api/scripts/refresh_attention.py`; `deploy/{run-attention-voices.ps1,register-attention-voices-tasks.ps1}`; `api/analytics/attention/sources.py`; `api/tests/scripts/test_refresh_attention_p1b.py`; `api/tests/deploy/{test_attention_voices_deploy_shape,test_register_attention_voices_tasks_shape}.py`; `api/tests/analytics/attention/test_sources_p1b.py`; pin moves `api/tests/scripts/test_refresh_attention.py`, `api/tests/analytics/attention/{test_sources,test_sources_p1a}.py`.
- **WP7 (steps 49–58):** `api/tests/tooling_guards/test_p1b_guards.py`; `process/features/narrative-mindshare/active/narrative-zero-cost-pipeline_08-12-26/narrative-zero-cost-pipeline_SPEC_08-12-26.md` (`A-P1b-1`); `process/context/{all-context.md,tests/all-tests.md,context-changelog.md}`.

## 5. Commits
- Branch: `claude/narrative-p1b-voices` (PR #303)
- `7acd2477` — Merge `origin/main` (`f321b62c`) into `claude/narrative-p1b-voices` (`6c34846d`)
- `807dc843` — P1b WP0: foundation, carry-overs (WP0a/b/c), seeds, fixtures, owner probes
- `ff3f378c` — P1b WP1: registration, extra keys, voice list overlays, source/budget rows, dataset specs, source gate (Draft PR #303 opened)
- `1a18f5ec` — P1b WP2: pure tg_parse, news_parse, voice_day + PURE_MODULES guards
- `42fa524d` — P1b WP3: tg_fetch, news_fetch, voice_commit
- `57a5769e` — P1b WP4 + step 38: voice_lists, telegram_channels, news_gov, privacy & ledger tests
- `292ed5f2` — P1b WP5: list batch cards, kp kind pick, propose_list_change script, auto-proposal tests
- `a8d55de2` — P1b WP6: refresh_attention runners, night voice launcher & task, sources panel helper rows
- WP7 commit — P1b WP7: tooling guards, SPEC amendment A-P1b-1, context docs, final report

## 6. Tests run
| Command | Result | UTC Timestamp | Commit SHA |
|---|---|---|---|
| WP0 gate (`test_enrichment_probe_gate`, `test_enrichment_probe`, `test_dex_contracts`, `test_refresh_attention_close_archive_snapshot`, `test_refresh_attention_close_archive`, `test_close_fetch`, `test_p1b_hygiene`, `test_dex_contracts_card`, `test_dex_activity_run`, `test_p1b_probe_scripts`, `$PARITY`) | `32 passed` | 2026-12-15T07:37:30Z | `807dc843` |
| WP1 gate (7 new WP1 test files + 6 pin-moved test files + `$PARITY`) | `174 passed` | 2026-12-15T07:43:30Z | `ff3f378c` |
| WP2 gate (`test_pc_collector_guards`, `test_tg_parse`, `test_news_parse`, `test_voice_day`, `$PARITY`) | `100 passed` | 2026-12-15T07:49:32Z | `1a18f5ec` |
| WP3 gate (`test_voice_commit`, `test_tg_fetch`, `test_news_fetch`, `$PARITY`) | `81 passed` | 2026-12-15T07:56:35Z | `42fa524d` |
| Step 38 + WP4 gate (`test_voice_lists`, `test_llm_onboarding_store`, `test_telegram_channels_run`, `test_news_gov_run`, `test_p1b_privacy_and_ledger`, `test_voice_day`, `$PARITY`) | `96 passed` | 2026-12-15T08:07:29Z | `57a5769e` |
| WP5 gate (`test_voice_lists`, `test_voice_list_cards`, `test_propose_list_change`, `test_dex_contracts_card`, `test_llm_onboarding_{store,telegram,apply}`) | `116 passed` | 2026-12-15T08:14:30Z | `292ed5f2` |
| WP6 gate (`test_refresh_attention_{p1b,p1a,}`, `test_p1b_source_gate`, `test_attention_voices_deploy_shape`, `test_register_attention_voices_tasks_shape`, `test_sources_{p1b,p1a,}`, `$PARITY`) | `186 passed` | 2026-12-15T08:21:39Z | `a8d55de2` |
| WP7 guards (`test_p1b_guards`, `test_p1a_guards`, `test_pc_collector_guards`, `test_import_boundary`, `test_freshness_coverage_guards`) | `85 passed` | 2026-12-15T08:22:56Z | working tree |
| SPEC diff (`git diff -U0 -- <SPEC>`), context grep, forbidden files diff (`discovery.json`, `pyproject.toml`, `uv.lock`, `web/`, `CLAUDE.md`, `AGENTS.md`), LF check | `all clean (LF_OK)` | 2026-12-15T08:24:30Z | working tree |

### AC to Proving Test Mapping
- **AC-1 (v3 parity):** `test_v3_hash_pin.py`, `test_v3_differential_oracle.py`, `test_v3_parity_replay.py` (`$PARITY`).
- **AC-2 (Effective attention & C3 before cap):** `test_voice_day.py::test_a_eff_follows_effective_attention`, `test_c3_is_taken_before_the_per_voice_cap_of_3`, `test_telegram_channels_run.py::test_known_day_values_and_extras`.
- **AC-3 (Voice sketch for breadth floor):** `test_voice_day.py::test_voice_sketch_is_the_16_smallest_distinct_hashes_sorted`, `test_p1b_registration.py` (`news_gov.breadth_kind == "voices"`).
- **AC-4 (90% effective coverage, canary, median, no-backfill, A-P1b-1):** `test_voice_day.py`, `test_voice_commit.py`, `test_telegram_channels_run.py`, `test_news_gov_run.py`.
- **AC-5 (Matcher precision & no stored text/author/URL/digest):** `test_voice_day.py::test_short_and_common_tickers_follow_the_real_matcher`, `test_p1b_privacy_and_ledger.py`.
- **AC-6 (Free limits, 418/429 halts, worst-case ledger):** `test_tg_fetch.py`, `test_news_fetch.py`, `test_p1b_budget_rows.py`, `test_p1b_privacy_and_ledger.py`, plus owner check `OH-P1b-01`.
- **AC-16 (Source registration, datasets, panel rows):** `test_p1b_registration.py`, `test_p1b_dataset_specs.py`, `test_sources_p1b.py`.
- **AC-17 (Stdlib-only parsers, pure modules, tooling guards, no new deps):** `test_tg_parse.py`, `test_news_parse.py`, `test_pc_collector_guards.py`, `test_p1b_guards.py`.
- **AC-18 (Pending terms rows, switches off, defence-in-depth gate):** `test_p1b_source_rows.py`, `test_p1b_source_gate.py`, `test_refresh_attention_p1b.py`.
- **AC-19 (Night launcher, UTC scheduled task, time budgets, owner switch-on):** `test_attention_voices_deploy_shape.py`, `test_register_attention_voices_tasks_shape.py`, `test_refresh_attention_p1b.py`, plus owner checks `OH-P1b-02`..`OH-P1b-06`.

## 7. Tests NOT run
- Owner-only live probes `p02_telegram_probe.py` and `p11_news_probe.py`: never run by agents or CI (D-32).
- Full local `PYT api -q` run: per owner testing rule (15-12-26), touched test files + `$PARITY` were run locally per package, and GitHub CI runs the full 2-shard `api — pytest (1/2)` & `(2/2)` plus `web — vitest, tsc, island build` on the PR #303 head SHA.

## 8. Deviations
- **Shipped defaults (P-02 / P-11 not run yet):** `TELEGRAM_PAGE_CAP = 5`, `FEED_MAX_BYTES = 4_000_000`, `DISCOURSE_PAGE_CAP = 2`, `HN_WINDOW_CAP = 8` (PLAN Pins 1–2).
- **Carried plan deviations:** `X-1` (`FeedPacer` does not forward per-feed 403/418/429 to shared ledger), `X-2` (HN 12h half-open window bisection), `X-3` (Telegram cookies cleared per response, no redirects), `X-7` (`voice_lists.batch_lines` single source of card lines), `X-8` (fixed `HEADER_CHARS` 3900-char pre-check + `CardTooLargeError` -> `invalid`), `X-9` (sources panel helper rows use existing `_p1a_helper_row` states; full AC-16 panel states in P3).
- **Decisions D-1 to D-11:** all implemented per PLAN (`D-1` 90% coverage + canary, `D-2` voice independence + `xk`, `D-3` no redirect follow + 3-day `moved` update-url, `D-5` switch-on bars 30 / 10+8 + weekly note, `D-6` candidate kinds `aggregator/research/onchain` + `kp`, `D-7` syndication dedupe link + Jaccard 0.70 / containment 0.85, `D-8` yield, `D-9` 06:30 UTC late-start, `D-10` >20% suspended & systemic guard, `D-11` one-time `--initial` seeding script only).

## 9. Blockers
- **Waiting for independent review (Step 56):** PR #303 is ready for independent review by a separate agent and owner diff check on the SPEC amendment `A-P1b-1` (Step 50).
- Note on CI shard 2/2: an earlier Draft PR #303 CI run hit a pre-existing Pair Trading fixture setup error in `api/tests/pair_trading/test_section_staleness.py` (`PAIR TRADING FIXTURE DID NOT COME OUT AS DESIGNED`); the owner has a separate Copilot agent fixing that outside P1b scope.

## 10. Follow-up
### Owner-run checks (Step 53, not agent work)
- **OH-P1b-01:** Run `p02_telegram_probe.py` and `p11_news_probe.py` on the owner PC to confirm real page shapes / feed depths.
- **OH-P1b-02:** Register `deploy\register-attention-voices-tasks.ps1`, verify `Get-ScheduledTask mysite-attention-voices | Select -Expand Triggers` shows two `StartBoundary` values ending in `Z` (`T00:30:00Z` and `T04:30:00Z`), and inspect the first night's lines (Telegram first, news a night later).
- **OH-P1b-03:** Confirm the first live collector lines (`ok channels=... day=written`, `ok feeds=... day=written`).
- **OH-P1b-04:** Approve the initial `channel-list` and `feed-list` Telegram batch cards (each approval is the per-entry terms decision).
- **OH-P1b-05:** Confirm the voice salt file exists outside the repository and is backed up.
- **OH-P1b-06:** In the owner's terms-approval commit for `sources.json`, also update `api/tests/pair_trading/test_p1b_source_rows.py::test_new_source_rows_are_pending_until_the_owner_approves` and nothing else.

### Switch-on procedure (Step 54, owner actions in order)
1. Run P-02 & P-11 on the owner PC; note any feeds shallower than 28.5h so they can be rejected on the card.
2. Confirm `llm_onboarding.json` has `mode: live` (note: `live` also applies coin, pair, and definition cards for real; `shadow` only records), set `$env:SCREENER_DATA_ROOT` to `DataRoot` from `%LOCALAPPDATA%\my_site\deploy.psd1` in the same PowerShell window, and run `uv run --project api --frozen python api/scripts/propose_list_change.py --initial both`. Approve the cards in Telegram after reviewing the terms host on every line.
3. Verify the switch-on bars are met (>=30 Telegram channels; >=10 feeds and >=8 forums for news).
4. Approve the four `sources.json` rows (`telegram-preview`, `news-feeds`, `discourse-forums`, `hn-algolia`) in one reviewed commit (with OH-P1b-06 pin move).
5. Run `powershell -NoProfile -ExecutionPolicy Bypass -File deploy\register-attention-voices-tasks.ps1`.
6. Enable `attention_telegram_channels` and, a night later, `attention_news_gov` in `<DataRoot>\state\system_toggles.json`.
7. Check the next night's summary lines; later list changes arrive automatically as Telegram cards.

### P3 hand-off notes (Step 58)
- `source_impl` entries for `telegram_channels` and `news_gov` are single-store each.
- Breadth floors `8` (`telegram_channels`) and `3` (`news_gov`, enabled by `breadth_kind="voices"` in Step 10) read from `voice_sketch`.
- Outlet-level overlap across `telegram_channels` and `news_gov` is intentionally not merged across sources.
- `views` and `reactions` extras are read between 00:30 and 06:30 UTC (not comparable across slots; calibration candidate `S-01`).
- `_meta/_completeness/<day>.json` documents are the source for AC-16 universe coverage in P3.

## 11. Context cost
- Files loaded: `AGENTS.md`, `narrative-zero-cost-pipeline-p1b_REF_15-12-26.md`, `narrative-zero-cost-pipeline-p1b_PLAN_15-12-26.md` (by section), `narrative-zero-cost-pipeline-p1b_LISTS_15-12-26.md`, `narrative-zero-cost-pipeline_SPEC_08-12-26.md` (AC-4, FR-11, B16 only), `process/context/{all-context.md,tests/all-tests.md,context-changelog.md}` (Step 51 only).
- Tools used: `read_file`, `write_file`, `edit_file`, `run_command`, `manage_task`.
