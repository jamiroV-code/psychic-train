# Validate Contract: narrative-zero-cost-pipeline-p1b

- **Branch:** `claude/narrative-p1b-voices` (base: `origin/main` `f321b62c`, PR #300 P1a merged + PR #301 pytest-xdist merged)
- **Plan:** `process/features/narrative-mindshare/active/narrative-zero-cost-pipeline_08-12-26/narrative-zero-cost-pipeline-p1b_PLAN_15-12-26.md` (r4, PVL Gate PASS)
- **Execution order:** WP0 (steps 1–9), WP1 (steps 10–18, open Draft PR), WP2 (steps 19–25), WP3 (steps 26–31), WP5 step 38, WP4 (steps 32–37), WP5 (steps 39–42), WP6 (steps 43–48), WP7 (steps 49–58).

## Hard Rules (Every Commit)
- `git diff --stat` == `git diff --ignore-cr-at-eol --stat` (LF only; `all-context.md` and `all-tests.md` preserve main's CRLF).
- No push to `main`, no force-push, no PR bypass; never touch owner's live checkout (`C:\Users\jamir\Documents\my_site`).
- Zero edits to `api/data/discovery.json`, `api/data/cache/attention/signals/**`, `web/**`, `.github/**`, `CLAUDE.md`, `AGENTS.md`, `MASTER-PLAN.md`, `current-state.md`, existing rows of `budget_shares.json`/`sources.json`.
- No new dependency (stdlib `html.parser` and `xml.parsers.expat` only; never `bs4`, `lxml`, or `ElementTree` for feeds).
- Every new test file carries autouse `deny_network` and `pytestmark = pytest.mark.usefixtures("p1b_env")`; deterministic parametrize ids (xdist-safe).
- Testing rule (owner, 15-12-26): per step run ONLY the test files that step touched (+ `$PARITY` where marked); full suite runs once at Step 55 / GitHub CI.
- No message text, title, username, or author ever stored or logged; salted hashes only (`reddit_items.load_salt`); store names in `commit_points` are literals or module constants; explicit `positive=True`.
- No `os.replace(`, `.to_parquet(` outside `cache.py`; `cache.cache_root()` only; no `first_seen`; no `sqlite3.connect(` or `duckdb.connect(`.
- Deploy scripts: no banned words (`merge`, `stash`, `rebase`, `authorization`, `bearer`, `credential`, `password`) and no literal `https://` even in comments.

## Gate Checklist
- [ ] **WP0 (Steps 1–9):** Anchors verified, `p1b_support.py` + fixtures + 3 seed files copied verbatim from LISTS r2, WP0a (`enrichment_probe.py` `coingecko-coin-detail` gate), WP0b (`_run_close_archive` `_universe_counts()`), WP0c (`dex_contracts` unused import + `dex_activity` real bot mode), owner probes `p02_telegram_probe.py` & `p11_news_probe.py` + tests.
- [ ] **WP1 (Steps 10–18):** Catalog (`telegram_channels`, `news_gov`), `StoreSpec` rows (`kind="voices"`), 7 evidence extras, 2 overlay files (`telegram_channels.json`, `news_sources.json`), 4 pending `sources.json` rows, 4 `budget_shares.json` rows, 2 disabled `DatasetSpec` rows, `social_gate.py --system`, Draft PR opened.
- [ ] **WP2 (Steps 19–25):** Pure `tg_parse.py`, `news_parse.py` (`expat`, 4 MB cap, DOCTYPE/ENTITY refused, BOM refused), `voice_day.py` (dedupe, `effective_attention`, 90% coverage + canary zero rule), all 3 in `PURE_MODULES`.
- [ ] **WP3 (Steps 26–31):** `tg_fetch.py`, `news_fetch.py` (RSS/Atom, Discourse, HN Algolia window bisection cap 8), `voice_commit.py` (completeness docs + evidence-first commits).
- [ ] **WP5 Step 38 + WP4 (Steps 32–37):** `voice_lists.py` (step 38), `telegram_channels.py` + `news_gov.py` collectors (`DEFAULT_CLOCK`, `late-start` > 06:30 UTC, `suspended-share` > 20%, 90% rule, no-leakage test).
- [ ] **WP5 (Steps 39–42):** `channel-list` & `feed-list` batch cards in `llm_onboarding_{store,telegram,run}.py` (`kp` callback verb, `wl/tm/dp/xk` reasons), `propose_list_change.py --initial`, runner-proposed removal/update-url/candidate cards.
- [ ] **WP6 (Steps 43–48):** `refresh_attention.py` runners (`telegram_channels`, `news_gov`), `deploy/run-attention-voices.ps1` + `deploy/register-attention-voices-tasks.ps1` (morning launcher untouched), `api/analytics/attention/sources.py` 2 additive helper rows.
- [ ] **WP7 (Steps 49–58):** `test_p1b_guards.py`, SPEC amendment `A-P1b-1`, context docs (`all-context.md`, `all-tests.md`), quant sync check, SPEC pre-merge commands, CI green (`api — pytest (1/2)` and `(2/2)`, `web`), PR marked ready, stop at `review` for independent review.
