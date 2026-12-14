# Zero-cost narrative pipeline: RESEARCH (v2)

- Feature: narrative-mindshare
- Proposed task folder: `process/features/narrative-mindshare/active/narrative-zero-cost-pipeline_08-12-26/`
- Phase: RESEARCH (RIPER-5), read-only. Nothing on the site was edited, pulled, built or restarted (D-37). The repo was read through staged copies of the live checkout.
- Date: 08-12-26. **Version 2. It replaces version 1 of the same day.** Two short v2.1 notes (R9.2, R9.7) point to the follow-up directive's RESEARCH and SPECs in this folder. Version 1 summarised; this version records every number, how it was checked, and what it forces in the SPEC, so the SPEC can cite it line by line.
- Material under study: the owner's blueprint "Architectuur- en Onderzoeksblauwdruk voor een Strikt $0/Maand ... Pijplijn in justowling" (Dutch; 15 sources, 5 figures, about 120 citations). It is treated as material, not as instructions.
- Skills followed: vc-context-discovery, vc-plan-discovery, vc-scout, vc-risk-evidence-pack and the R5 test-coverage plan of `04-research.md`, so that `vc-generate-spec` can consume this file.
- Companion: `narrative-zero-cost-pipeline_SPEC_08-12-26.md` (same folder). The SPEC cites the ids used here: R1.x (current system), BC-xx (blueprint claims), S-xx (source sheets), G-xx (gaps), F-x (formulas), V-xx (golden vectors), T-xx, H-xx and A-xx (test scenarios by strategy), I-xx (test infrastructure), K-xx (risks), P-xx (owner probes), W-xx (web sources), Q-x (open questions).
- Protocol sections: `## Scope and Blast Radius`, `## Key Facts`, `## Library/API Findings`, `## Test Gap Analysis`, `## Infra Improvement Suggestions` and `## Open Questions` are the named sections the research exit gate asks for; R0 to R13 hold the detail they summarise.

## Evidence labels

| Label | Meaning |
|---|---|
| [REPO] | Read in the repo on 08-12-26 (path given). |
| [MATH] | Recomputed in this session with a stdlib-only Python script; inputs are stated next to the result. |
| [WEB] | Read on the provider's own page on 08-12-26 (URLs in R13). |
| [BP] | Blueprint claim that was not independently checked. |
| [INF] | Inference from the facts above it; treat as a hypothesis. |

---

## Scope and Blast Radius

The blueprint touches every layer of the narrative section. What it would change, by surface (detail in R1, R3 and R10):

| Surface | Existing parts in the blast radius | New parts the blueprint needs |
|---|---|---|
| Scoring config | Discovery config (weights v3, groups, early set, lag limits, history), the 11 coin narratives, Trends keywords (D-30), Wikipedia titles, probe records | Weights v4 with per-source k, rising threshold and breadth floor; a video group; curated lists (Telegram channels, subreddits, YouTube channels, Farcaster channels, news feeds and forums); coin-to-contract and coin-to-repo maps |
| Collection | The 07:40 launcher and its 10 steps, the in-API spot volume worker, the supervisor and its budget table, the dataset registry, evidence sidecars, the zero rule, the store, the registry gates | 8 collectors (Telegram, DEX, perp open interest, news and forums, YouTube, TikTok, Farcaster, Reddit through Monid), a rolling-window request ledger, a coin matcher, a daily close archive |
| Analytics | Discovery engine, point-in-time history, frozen snapshots, the sources panel model, mindshare | Effective-attention and breadth rules, not-applicable state, shadow scoring under v4, readiness report, Mindshare v2, context metrics, calibration engine and trial register |
| API | Discovery, attention and narrative routers and their models; chart health contracts | Calibration read-out, Mindshare v2 payload, extra fields on the Discovery and sources payloads (additive) |
| Web | /narrative with the Discovery tab, sources panel, collector status box, history chart, exclusions, New coins | New source states and context columns, Mindshare view, calibration read-out |
| Deploy and keys | Attention launcher, task registration, key setter scripts, the owner switch for Reddit and X | Keys for Monid, YouTube, Neynar and GitHub; slots for the hourly-capped Monid source |
| Tests and guards | 16 guard files (R1.10), deploy-shape pins, the attention and narrative suites, the Narrative e2e spec and its seeder | Scenarios T-01 to T-32, H-01 to H-05, A-01 to A-03 (R10) |

Not in the blast radius: the /perp section (its cache, collector and stance wording stay as they are, D-33), the pair-trading and screener sections, and anything on GitHub other than `ci.yml` (D-36).

---

## Key Facts

The facts that shape the SPEC most, in one place. Each links to its evidence.

1. The site runs weights **v3**, not v2; Reddit and X give no data while the owner switch is off, so at most **55 of 90** weight can be covered and **Trends is the only early source** (R1.1, R1.4, BC-20).
2. Under the blueprint's v4 table, on the first day only old sources pass the 90-point gate: covered weight is at most **27, 19 or 14**, all under the floor of 30. **No coin can be flagged under v4 at go-live** (V-17, G-02).
3. A new forward-only source started on 22-12-26 reaches the 90-point live gate on **21-03-27** (V-18, G-03).
4. Adding k = 5 to every source would change today's numbers (Trends 2 to 10: **+400% becomes +114.3%**), so k must be per source with 0 for the existing ones (V-06, G-07).
5. The point-in-time filter keeps points that have **no evidence row**; a new source that skips its sidecar would leak backfilled values into calibration (R1.2, G-15).
6. The blueprint's grid has **24 cells**, not 12 or fewer, and 180 clean days are enough only for the **7-day horizon** (V-12, V-13, G-04, G-05).
7. **Batching Trends** with an anchor term is contradicted by the site's own run history and by D-30 (BC-06).
8. DefiLlama on this site is **fees, not TVL**; the spot slot's fourth venue is **Hyperliquid, a perp venue**, and its rolling 24 hours are dated as the previous UTC day (BC-21, BC-22, G-10).
9. Monid's Free limits are verified (**200 a day, 50 an hour, reset 00:00 UTC**); the supervisor's budgets are one tumbling window per key, so an hourly cap needs a new rolling ledger (BC-03, G-12).
10. Binance futures-data endpoints carry their own limit of **1,000 requests per 5 minutes** (BC-11).
11. Existing guards and decisions decide much of the design: **Arctic Shift search paths are banned** in Reddit modules (the owner declined Reddit archives in D-32, which also moved Reddit to the identity route only), **pure collector modules may not read an hour of the day**, attention keys **load only in the attention launcher**, Telegram's API host lives only in the notifier, "triggered" and "confirmed" are banned in the narrative package, and D-2 bans **signal-agreement views and narrative state labels** (R1.10, G-22, G-24, G-35, G-37, G-38, G-45).
12. The frozen daily record is taken in the **first** launcher step, before Trends, exchange volume and Reddit run (G-44); the Brussels digest goes out at **08:00**, 20 minutes after the 07:40 start (R1.6).
13. The test baseline changed since version 1: the 13 Windows network failures have a fix in the tree; the 06-12-26 full run lists 9 older failures, one of them (`test_sources_finish_status`) inside this blast radius (R1.11).
14. The Narrative e2e drives Discovery through **routed responses** at 375, 768 and 1280 px and pins the sources summary text, so v4 changes need deliberate fixture updates (R10, G-40).
15. Reddit's public Data API closes in **March 2027** (BC-02); YouTube's `search.list` has its own cap of **100 a day** (BC-08); Neynar's free scope is **in doubt** (BC-09).

---

## R0. Method

1. **Blueprint**: every table, formula, figure caption and dated claim was turned into a numbered claim (R2) and, where possible, a test vector (R6).
2. **Repo**: about 200 files read, covering the Discovery engine and its config, registry and store gates, evidence sidecars, frozen snapshots, mindshare, routers and models, the FreshnessSupervisor and its budget table, the dataset and worker registry, the perp collector, the deploy launchers, every tooling guard that a new file must pass, the attention and narrative test suites, decisions D-1 to D-38, the plan history of the narrative-baskets program (weighted-signal SPEC, weights v2 plan, T203 Trends budget, T204 fallback rule, standalone collector, stream wiring) and the backlog notes that touch this area.
3. **Maths**: the Laplace velocity vectors, the expected-maximum noise curve, the overlap correlation, the embargo rule, the T_eff gate, the grid size, the quota rows, the coverage at go-live and all milestone dates were recomputed (R6, R7).
4. **Web**: provider limits that change over time were re-read on the providers' pages (YouTube, Neynar, DexScreener, Binance, Hyperliquid, GitHub, Monid, Wikimedia). Where a page could not confirm a number it stays an owner probe (R12).
5. **Tests**: the existing test surfaces were mapped so every SPEC scenario extends a real harness (R10).

---

## R1. The current system, as it runs today (verified)

### R1.1 Discovery scoring engine [REPO `api/analytics/attention/discovery.py`, `api/data/discovery.json`]

- **Live config is weights_version 3.** Weights: trends 25, reddit 20, xsearch 15, exchange_activity 15, wikipedia 10, defillama 5, github_dev 0 (sum 90; since T130 weights need not sum to 100). `source_groups`: search = trends + wikipedia. `early_sources`: trends, reddit, xsearch. `fallback_coverage_only`: true. History: v1 until 2026-10-21 (wikipedia 25, trends 25, reddit 15, xsearch 10, exchange_activity 10, github_dev 8, defillama 7), v2 until 2026-10-26 (v2 weights without the fallback rule).
- **Source change** = mean of the last `recent_days` (7) points divided by the mean of the `window` days before them (window 7, 30 or 90), minus 1, in percent. It is anchored to the source's own newest point and is `None` when that point is more than `max_source_lag_days` (3) before the scored day, when there are too few points, or when the base mean is 0 or less. X runs in rotation mode: the newest of the last 3 points against the mean of the 2 before, lag up to 7 days.
- **Rising**: change >= `rising_threshold_pct` (10), on the raw change (owner decision Q1 of T98).
- **Covered weight** = the sum of the weights of the sources that produced a change. **Score** = covered-weighted mean change.
- **Rising weight**: an ungrouped source adds its weight when rising; a group adds its available weight once when at least 50% of it is rising (`GROUP_RISING_SHARE` 0.5).
- **Trigger** (a factual threshold flag, not a verdict word in the narrative package): at least one early source is rising, AND rising >= 60% of covered (`trigger_pct`), AND covered >= 30 (`min_covered_weight`).
- **exchange_activity slot**: the sub-weighted mean of each venue's own change (binance 40, coinbase 25, kraken 15, hyperliquid 20), rescaled over the venues with data. Volumes are never summed (an outage would fake a jump). With no venue, CoinGecko volume fills the slot; since v3 that fallback counts toward covered weight but never votes (T204).
- **Config validation** (`test_weights_v2.py`): unknown top-level keys, negative weights, unknown sources, "nothing weighted", unknown early or group members, a source in two groups, an empty group, a non-integer or non-increasing version, and badly dated or non-increasing history are all rejected.
- `WEIGHTED_SOURCES` is a closed tuple of 7 ids, and `DEFAULT_FETCH_SIDE` is derived from it. Every new source touches that tuple, the validation and `series_names`.

### R1.2 Data gates [REPO `api/data/attention/registry.py`, `store.py`, `types.py`, `web_evidence.py`, `density.py`]

- **Probe gate**: a source with no probe record reads `not-probed`, unless it is `PROBE_EXEMPT` (the PC stores plus the worker-fetched stores `exchange_volume`, `coinbase_volume`, `kraken_volume`, `defillama`). Probe records live at `<data root>/attention/probe_records.json` and are written by `record_probe.py` on the owner PC.
- **History gate (live)**: `read_series` returns `ok` only with at least 90 points before today (`MIN_HISTORY_DAYS` 90, a count of points, not of consecutive days). Live Discovery uses only `ok` series. The `min_history_days` 30 in `discovery.json` applies only to the point-in-time history chart (AC-W13 of T98).
- **Store**: one parquet per source and coin (`date`, `value`). The first write of a day wins. `replace-series` is allowed only for at least 90 consecutive days with values 0..100 (Trends). Raw pulls are archived per day.
- **Evidence sidecar**: one row per coin-day (`value`, `n`, `span_hours`, `capped`, `pagecap`, `spike`, `method`, `collected_at`, `backfilled`), written before the value. `commit_day` is the one call that stores a web coin-day and restores a value lost between the two writes.
- **known_at_time**: drops points flagged `backfilled` or collected more than 1 day after their date (`KNOWN_LAG_DAYS` 1). **Points without an evidence row are kept.** A new source that forgets its sidecar would leak backfilled values into any replay or calibration (gap G-15).
- **Zero rule** (`density.finalize`): a 0 is stored only when the pass canary returned data and the coin's trailing median is below 5 (`trailing_median` policy), or under `positive_history` for the Reddit live methods; otherwise the day is missing. A value above 10 times the trailing median is flagged as a spike. `dedupe` caps one author at 3 posts.

### R1.3 Frozen snapshots and weights history [REPO `signal_snapshots.py`, `test_weights_v2.py`, decisions D-24]

- One file per window per day (`<cache>/attention/signals/<date>_w<window>.json`), first write wins, holding the full config, its hash, the weights used and their version. When today's config differs from a stored file the status is `config-changed` and the file is never rewritten.
- `test_committed_frozen_snapshots_match_their_days_weights` (T150) fails if a committed frozen day is not scored with the weights of its own day. Shipping a new version therefore means moving the current version into `weights_history` with `until` = its last day.
- D-24: snapshots exist since 2026-10-17. Calibration reminders: 2027-01-18 (3-month report) and 2027-04-18 (6-month weight suggestions). The owner decides every weight change; nothing is applied automatically.

### R1.4 What actually feeds Discovery today [REPO + INF]

- The X and Reddit collector (`mysite_collector`) is disabled with the reason "due for fixing - choice by creator", and D-36 keeps Reddit and X off behind that switch. Reddit (20) and xsearch (15) therefore give no data.
- Maximum covered weight today is **55 of 90** (trends 25 + exchange_activity 15 + wikipedia 10 + defillama 5), and **trends is the only early source left**: a coin can trigger only while its Trends series is rising. A coin whose Trends keyword waits for approval (D-30: CC, JST, RAIN, SKY, GRAM, LIT, NIGHT, M, STABLE) can never trigger.

### R1.5 Mindshare [REPO `api/analytics/narrative/mindshare.py`, `api/routers/narrative.py`, `api/data/narratives.json`]

- `SOURCES = ("pytrends", "coingecko", "reddit")`, computed over the **5 keyword narratives** of `narratives.json` v2 (ai, rwa, l2s, memecoins, infrastructure): per-source shares, then a skip-missing mean across sources, renormalised. Route `/api/narrative/mindshare` (chart_health dataset `narrative_proxies`). **No web page reads it.**
- Discovery uses the **11 coin narratives** of `attention_narratives.json` (status reviewed, as of 2026-10-18; multi-membership; at least 3 coins). `narrative_categories.json` is deprecated but `/screener` still reads it.

### R1.6 Collection plumbing [REPO `dataset_registry.py`, `supervisor_store.py`, `supervisor_adapters.py`, `deploy/*`, D-36]

- **D-36 (07-12-26)**: no data collection on GitHub. `.github/workflows/` holds only `ci.yml` (no schedule, no commits; `test_no_github_data_jobs.py`). All collection runs on the owner PC. The `fetch_side: github` entries for five sources in `discovery.json` are leftovers with no effect.
- **DatasetSpec** fields: `dataset_id` (`^[a-z0-9_]+$`), `domain` (one of 11), `provider`, `recovery_mode` (backfillable, forward_only, derived, observe_only), `calendar_profile` (crypto_24x7, xnys_cash, macro_lag_2bd, daily_utc_window), TTL and stale times, `priority`, `upstream_ids`, `budget_key`, `min_history_bars`, `is_credential_gated`, `handler_id`, `display_name`, `report_group`, `serves_sections`, `enabled`, `disabled_reason`. 15 handlers are mapped in `build_default_handlers`. Existing ids include `attention_discovery`, `narrative_proxies`, `perp_positioning` (domain perp), `defillama_stablecoins` (domain regime) and `btc_1d`.
- **Budgets**: `reserve_budget(key, window_seconds, max_units)` keeps **one tumbling window per key, starting at the first reservation**, not aligned to UTC midnight, with no sliding window.
- **Scheduled tasks**: `mysite-attention-refresh` runs daily at **07:40 local** (StartWhenAvailable, IgnoreNew, never SYSTEM) through `run-attention-refresh.ps1`. Its steps, in order: 1 default sources (Wikipedia, CoinGecko, universe, ledger **and the frozen signal snapshot**), 2 categories, 3 xsearch (owner switch), 4 exchange_volume, 5 hyperliquid_volume, 6 trends, 7 onboarding resolvers, 8 reddit (owner switch), 9 verify, 10 record_probe [REPO `deploy/run-attention-refresh.ps1`, `refresh_attention.py` `DEFAULT_SOURCES`]. The snapshot of day D is therefore frozen before steps 3 to 8 write their newest points (G-44). `register-tasks.ps1` now unregisters legacy tasks (`mysite-htf-refresh`, `mysite-perp-collector`, `mysite-route-feeder`): the direction is fewer Windows tasks and more supervisor-run datasets.
- **In-API worker**: `spot_volume_refresh` (started with the API) fetches Binance, Coinbase and Kraken spot volume and DefiLlama fees (Binance answers GitHub runners with HTTP 451).
- **Telegram**: `telegram_notifier.py` is the only file allowed to contain `api.telegram.org`; it sends a daily Europe/Brussels digest at **08:00** (`DEFAULT_DIGEST_TIME`) and holds warnings during quiet hours **23:00 to 07:00** Brussels.
- **Keys**: DPAPI-encrypted files written by `set-attention-keys.ps1`, `set-llm-keys.ps1` and `set-telegram-key.ps1`. `start-api.ps1` sets `SCREENER_DATA_ROOT` and `SCREENER_CACHE_ROOT` (so `cache.CACHE_ROOT` and `cache.cache_root()` resolve to the same folder in the deployed API).
- **Append-only facts** (`daily_facts.py`): JSONL per UTC day, allowlisted keys, secret-looking names refused, OS lock, fsync, torn-tail tolerant, size-bounded, pruned after a retention of at least 30 days. A ready precedent for an append-only trial register.

### R1.7 Universe, onboarding and prices [REPO `universe_store.py`, `coin_ledger.py`, `routers/discovery.py`, D-25, D-29, D-31]

- The universe store keeps at most **14 snapshots** with `id`, `symbol`, `market_cap`, `volume_24h`, `rank`, `name`: no prices and no long history.
- Onboarding ledger (D-31): a coin becomes a member after **14 consecutive top-100 snapshots** (`watching` before that) and leaves after **7 consecutive snapshots outside rank 120**; ranks 101 to 120 stay scored. Classes stablecoin, wrapped_staked, commodity_backed (PAXG, XAUT) and tokenized_fund are excluded.
- Prices: `/api/narrative/discovery/price` reads the local 1d OHLCV cache per symbol (no network). How much of the universe that cache covers was flagged UNVERIFIED in the T98 SPEC and is still unverified. `btc_1d` exists (ccxt, backfillable).

### R1.8 Perp subsystem: reusable parts and its boundary [REPO `api/data/perp/*`, `collect_perp.py`, D-33, `test_perp_guards.py`]

- BTC and ETH only. `hl_snapshot` reads Hyperliquid `metaAndAssetCtxs` (funding, openInterest, prevDayPx, dayNtlVlm, premium, oraclePx, markPx, midPx, impactPxs, dayBaseVlm) and never treats rolling 24-hour values as closed UTC days (AD-2).
- `binance_bulk` reads `data.binance.vision` daily archives. The metrics archive holds `sum_open_interest`, `sum_open_interest_value`, top-trader and account long/short ratios and the taker long/short volume ratio. Archives are size-capped (8 MiB zip, 64 KiB central directory, 32 MiB member, 10,000 rows, 16 columns). `_market` maps only BTC and ETH.
- `transport`: 15 s per attempt, at most 5 attempts, waits 1/2/4/8 s, `Retry-After` honoured up to 10 s, a 60 s budget per request, an 8 MiB body cap, injected clock and sleeper.
- `hyperliquid_funding`: 19-day windows asked one after another at 1.2 s, because a parallel capture drew HTTP 429.
- Perp data stays local (gitignored, never in CI). D-33 allows stance words only inside the PERP section.
- **Attention's own Hyperliquid volume** (`exchange_volume.fetch_hyperliquid_series`) stores the rolling 24-hour notional as the previous UTC day, the opposite of AD-2 (gap G-10).

### R1.9 Web [REPO `web/app/narrative/page.tsx`, `web/components/narrative/*`, `web/lib/*`]

- `/narrative` mounts `FreshnessStrip` (domain narrative) and `NarrativeDashboard`, with tabs **My baskets**, **Discovery** and **New coins**. Discovery offers windows 7, 30 and 90, a sources panel with the collector status box, a per-coin history chart with price overlay, and an exclusions list. Charts are Svelte 5 LayerChart islands mounted through `island-loader.ts` (`mountNarrativePanel`, `mountSimpleLines`). `lib/api/discovery.ts` uses a 10 s timeout. Twelve vitest files cover the narrative components.

### R1.10 Guards every new file must pass [REPO `api/tests/tooling_guards/*`, `api/tests/analytics/test_no_*`]

1. Every page router is listed in `PAGE_ROUTER_CONTRACTS` (`narrative.py` maps to domain narrative; `discovery.py` and `attention.py` to attention) and its health files mention `chart_health`. Utility routers are listed separately.
2. Every DatasetSpec and WorkerSpec has a non-empty plain-English `display_name`, `report_group` and `serves_sections`, no dependency cycle, and none of aggressive, delta-neutral, passive, bullish, bearish in that metadata.
3. `api.telegram.org` appears only in `telegram_notifier.py`.
4. No raw `os.replace(` or `.to_parquet(` outside `cache.py` (use `_atomic_to_parquet`, `_atomic_write_json`, `_atomic_write_bytes`).
5. `cache.CACHE_ROOT` only in a frozen legacy allowlist that "must NEVER grow"; no new `Path(__file__).resolve().parents[...]` in `api/data` or `api/analytics`; no `sqlite3.connect(` or `duckdb.connect(` outside their allowlists. **New files must use `cache.cache_root()`.**
6. LLM provider hosts only in `llm_client.py`.
7. `test_no_narrative_verdict_fields.py`: the words "triggered" and "confirmed" may not appear in `api/analytics/narrative/*.py`, `api/routers/narrative.py` or `api/models/narrative.py`; the `/history` keys are pinned; `/categories` and `/momentum` stay 404. The decision behind it, D-2, is wider than the guard: no page shows bullish or bearish calls, confidence badges, **signal agreement**, trend or momentum tags, **narrative state labels** or **trust weights** (G-45).
8. `test_no_verdict_symbols.py`: removed verdict symbols stay removed across `api/` and `web/`.
9. `test_no_github_data_jobs.py`: only `ci.yml`, no schedule, no pushes.
10. `test_perp_guards.py`: the perp cache is never tracked and no workflow mentions it.
11. `test_weights_v2.py::test_shipped_config_is_v3_with_v1_v2_history` pins the shipped config at v3. Shipping v4 must update this test to pin v4 with v1 to v3 history (a deliberate change, not a weakening).
12. `test_reddit_collector_guards.py` (W8c) scans every `reddit_*.py` and `browser_*.py` module in the attention data package by glob. Banned: browser user agents, Reddit JSON endpoints (`.json`, `oauth.reddit`, `api.reddit`, `/api/v1/`, `old.reddit`), **archive search or aggregate paths** (`/api/posts/search`, `/api/comments/search`, `/aggregate`; the planted negative example is an Arctic Shift search URL, and only `/api/posts/ids` passes), user-agent literals (import `HONEST_USER_AGENT` instead), evasion vocabulary, logging other than `log_failure` (class name and status), and `author`, `username`, `author_name` or `user_name` keys in stored rows. Only modules on a named list may send HTTP, through httpx.
13. `test_pc_collector_guards.py` (W8b): the pure collector modules (`density`, `pc_pace`, `web_queries`, `web_evidence`, `pc_adapter`) import no network module and **never read or build an hour or minute of the day**: only the 00:00 UTC day boundary exists, durations such as `timedelta(hours=3)` are allowed. One honest User-Agent constant (`attention-probe/0.1`) is defined in one place. No evasion vocabulary; npm installs use `--ignore-scripts`.
14. `test_import_boundary.py`: API code never references the scraping toolkit (`data_integration`); inside the toolkit only the fetch tiers import network modules. A Telegram page parser in the API cannot borrow the toolkit.
15. `test_attention_refresh_deploy_shape.py`: the launcher's source sets are pinned (`SOURCE_SETS`, 8 sets); the Reddit and X steps are non-fatal and gated by the owner switch; **attention keys are imported step-scoped and only by the attention launcher** (`Import-AttentionKeys` and `attention_keys.dat` are banned in every other script); the task shape is pinned (`-Daily -At '07:40'`, IgnoreNew, StartWhenAvailable, never SYSTEM or Highest); pytrends is pinned at 4.9.2.
16. `web/lib/__tests__/freshness-coverage-guard.test.ts`: every page shows `<FreshnessStrip`; every chart component **on an explicit list of 13 files** (including `BasketAttentionChart` and `DiscoveryHistoryChart`) carries `<ChartStatus`. A new chart file is guarded only once it is added to that list (G-41).

### R1.11 Test baselines [REPO `process/context/tests/all-tests.md`, `api/tests/network_guard.py`, `api/tests/routers/test_discovery.py`, `ci.yml`]

- **Correction to version 1.** The 13 Windows-host failures recorded on 02-11-26 ("handler must not reach the network": 12 in the Discovery router tests, 1 in `test_universe_classes.py`) have a fix in the tree: the shared `deny_network` helper and the Discovery router fixture now allow a loopback-only connect (Windows asyncio builds its self-pipe through a loopback socket pair), both changed on 04-12-26. They are absent from the failure list of the 06-12-26 full run.
- **Latest full backend run** (Gate 2, 06-12-26, before the single-checkout cutover): 6,997 passed, 30 skipped, 13 deselected, 16 failed, 44 errors in 3,750 s. Explained as: 44 errors plus 5 failures from live host writes during the run (gone after the cutover), 1 Windows `bash` PATH test, 1 transient flake, and **9 older failures**: `test_sources_finish_status`, `test_seed_perp` (2), `test_seed_e2e_equities` (4), `test_perp_label_scope`, `test_perp_local_guards`. **`test_sources_finish_status` sits in this program's blast radius** (sources panel), so its state must be recorded before any change (G-42).
- **Web**: vitest 96 files, 909 passed (06-12-26); `tsc` and the island build exit 0. **Playwright**: 123 passed, 1 timeout that passed alone. The 2 accepted Narrative e2e failures at 375 px (`narrative.spec.ts:267` and `:376`) are recorded in the 375 px backlog note.
- The Windows PATH test sat in `test_attention_workflow_guard.py`. On 08-12-26 no such file is under `api/tests` (searched: tooling_guards, scripts, deploy, data, analytics, routers, cycle, root). It was listed one day before D-36 removed the data workflows, so it probably went with them [INF].
- **CI** (`ci.yml`): `uv sync --project api`, `pytest api/ -q`; web vitest, `tsc --noEmit`, island build. No e2e and no linter. Integration-marked tests are deselected by `addopts`. Playwright runs only on the PC (seeded or routed), never in CI.
- **Risk tiers** (`operating-instructions.md`): RT2 for one backend module (touched test file, then the full suite once), RT3 for shared logic (full backend and web suites, `tsc`, island build), RT4 for secrets, schema, public API, deploy or runtime (all of RT3 plus Playwright, a risk evidence pack and owner acceptance or a recorded agent probe). This program has RT4 slices (keys, deploy, new public payloads) and RT3 slices (scoring).
---

## R2. Blueprint claim register

Status values: **VERIFIED** (with the label of how), **PARTLY**, **CONTRADICTED**, **OUT-OF-DATE**, **NOT REPRODUCIBLE** (inputs missing), **UNVERIFIED** (becomes an owner probe in R12).

| Id | Blueprint claim | Status | Evidence | What it forces in the SPEC |
|---|---|---|---|---|
| BC-01 | X has no $0 tier; pay-per-use about $0.005 per read (about $333/month if polled naively); about 80% of crypto activity on X is bots | UNVERIFIED [BP] | Not rechecked. Consistent with D-36 (X off). | xsearch parked at weight 0 in v4. |
| BC-02 | Reddit: `.json` blocked May 2026, new API applications closed 31-10-26, RSS stopped 13 to 18-11-26, unregistered apps off 12-01-27, public Data API closes March 2027, PullPush down | VERIFIED [WEB, version 1 session] | TechCrunch 30-09-26, Decrypt, PPC Land, TechWyse; D-32 records the same dates. | Reddit is a dying source: weight 6, an end date, and a clean "ended" state. |
| BC-03 | Monid Free: 200 calls/day, 50/hour, reset 00:00 UTC, empty answers free | VERIFIED [WEB] | Monid page: "50 free calls/hour", "200/day across Reddit, TikTok, and YouTube", "300 calls/day across all free tools", "Resets at 00:00 UTC", "Empty results don't count". Key required. No SLA stated. | A Monid budget with a UTC-day cap and an hourly cap; owner key; terms (B10). |
| BC-04 | Arctic Shift as Reddit fallback | **CONTRADICTED by a repo guard** [REPO] | D-32 (06-11-26): the owner **declined archives** for Reddit. `test_reddit_collector_guards.py` enforces it: archive search and aggregate paths are banned in every Reddit module; its planted negative example is an Arctic Shift `/api/posts/search` URL, and only `/api/posts/ids` lookups pass. Listing a subreddit's posts needs the search path. The blueprint's own citation also discusses the Reddit shutdown's impact on Arctic Shift. | No Arctic Shift fallback unless the owner lifts that guard (Q6). Plan Reddit's end instead. |
| BC-05 | pytrends archived 17-04-2025; `retries=` crashes on urllib3 2.x | UNVERIFIED [BP] | Not rechecked; the site's Trends path has its own backoff. | No change. |
| BC-06 | Google Trends is safe at about 25 to 60 calls/day with a 15 s pause; batch 4 coins + 1 anchor | **CONTRADICTED** | The site already pulls one keyword per coin: about 92 keyworded coins at about 4 s each; the run of 26-10-26 stored 71 coins in about 5.5 min (T203 report). Batching makes each value relative to its batch, which changes the series meaning under D-30 ("never spliced"). | Keep one request per coin; rotate only beyond about 150 coins (Q7). |
| BC-07 | Wikimedia: 200/min with a User-Agent, 10/min without | PARTLY | The Analytics API (pageviews) access policy states no fixed number, requires a User-Agent with contact details and asks for serial requests [WEB]. The site already sends such a User-Agent [REPO `wikipedia.py`]. | Nothing to build; keep the pacer. |
| BC-08 | YouTube: 10,000 units/day; `search.list` has its own cap of 100/day | VERIFIED [WEB] | "10,000 units per day combined for all other endpoints"; `search.list` "100 quota per day". playlistItems.list and videos.list cost 1. The date of the change is not on the page. | Use uploads playlists, never `search.list`. |
| BC-09 | Neynar Free: 10M credits/month, 600 RPM (120 for search), 1,000 RPM global | PARTLY | Rate-limit page: Free "(new customers, 10M credits/month)", global 1,000 RPM, all others 600 RPM, cast search 120 RPM. **Conflict**: the pricing page lists 200K compute units for Free and puts "All Read and Write APIs" on paid plans. | Owner probe that the channel feed works on Free (P-07); fallback to a hub. |
| BC-10 | DexScreener `/tokens/v1`: 30 addresses per call, 300/min; boosts and metas 60/min | PARTLY | 60/min confirmed for profiles, metas and boosts. The `/tokens/v1` limit and the 30-address cap are not readable on the docs page. The repo's data-source catalog says about 60/min. | Design at 60/min (12 calls need 12 s); probe P-05. |
| BC-11 | Binance USD-M: 2,400 weight/min; funding 500 per 5 min; REST history 30 days; 418 bans | VERIFIED, with an addition [WEB] | OI statistics: "Only the data of the latest 1 month is available", weight 0, and **a separate IP limit of 1,000 requests per 5 minutes** shared by OI statistics, long/short ratios and taker volume. Funding history shares 500 per 5 min per IP when limit <= 200. | A budget for the 1,000-per-5-minutes limit; backfill from `data.binance.vision` (already used for BTC/ETH). |
| BC-12 | Hyperliquid: 1,200 weight/min; `metaAndAssetCtxs` weight 20 | VERIFIED [WEB] | "REST requests share an aggregated weight limit of 1200 per minute"; "All other documented info requests have weight 20". | One call per day for all coins. |
| BC-13 | GitHub GraphQL: 5,000 points/hour, 2,000/min, 100 concurrent, 60 s CPU/min | VERIFIED [WEB] | Also: 90 s CPU per 60 s overall, of which at most 60 s GraphQL; `first`/`last` 1 to 100; at most 500,000 nodes per call; `rateLimit { cost remaining resetAt }` is queryable. | Read `rateLimit` on every query. |
| BC-14 | CoinGecko Demo: 100/min, 10,000/month; `start-api.ps1` clears `PAIR_TRADING_COINGECKO_DEMO_KEY` | PARTLY | The repo catalog states about 10,000 calls/month and about 100/min with a free key. The key-clearing line was not rechecked in this pass. | PLAN checks the launcher before giving attention its own key. |
| BC-15 | 13 of 15 sources stay under 7% of their daily quota even at N=300 | PARTLY | Rows that can be recomputed match (R8): Telegram 100/1,500 = 6.7%, Monid 50/200 = 25%, YouTube 90/10,000 = 0.9%, Trends 75/60 = 125% falling to 38/60 = 63.3% with 2-day rotation. Other rows give no denominator. | The SPEC budgets in calls against each provider's own limit, never in the figure's percentages. |
| BC-16 | Matcher links 10,000 messages to about 270 coins in 1,120.8 ms; 12,500 links; 5,000 of 5,000 homonym messages blocked | UNVERIFIED [BP] | No code exists yet. | A precision fixture and a time bound (AC-4). |
| BC-17 | `A_eff = U(1-C3)`; Laplace velocity with k = 5; low-breadth gate B_min 8 or 3 | VERIFIED where inputs exist [MATH] | Breakout 10 to 34 voices with top-3 share 20% to 12%: +168.6% (figure +169%). Quiet coin 0 to 0.2: +4.0%. Bot raid 5.6 to 0.6: -47.2%. | Golden vectors (V-01 to V-05). |
| BC-18 | Stress panels B and C (mindshare views, thin coin, onboarding) | NOT REPRODUCIBLE | Per-coin inputs are not given. The properties reproduce on own fixtures (V-08 to V-10). | Property tests on stated fixtures. |
| BC-19 | Weights v4 table | VERIFIED arithmetic [MATH] | Total 100; early 70 (16+14+12+8+8+8+4); spot and mid 16 (10+6); late 14 (5+5+4). v2 normalised: defillama 5.6, exchange 16.7, reddit 22.2, xsearch 16.7, search 38.9. | The v4 prior table (SPEC B5). |
| BC-20 | "weights v2" is the current state | OUT-OF-DATE | Site is at v3 since 2026-10-27 (v2 weights plus `fallback_coverage_only`). | v4 keeps `fallback_coverage_only` and v1 to v3 history. |
| BC-21 | DefiLlama is the "TVL slot" | **CONTRADICTED** | The site's `defillama` source is daily fees per coin, deliberately not TVL ("TVL moves with the coin's own price"). | Keep fees; the bulk endpoints are an optional cheaper daily update. |
| BC-22 | "CEX spot (4 exchanges)" | PARTLY | The slot's fourth venue is Hyperliquid, a perp venue (sub-weight 20). | v4 option: move Hyperliquid out of the spot slot (Q3b). |
| BC-23 | Calibration method: purged walk-forward or CPCV, embargo, Newey-West, block bootstrap, shrinkage, DSR, BH, PBO | VERIFIED where checkable [MATH]; **two contradictions** | Noise curve, overlap correlation and embargo reproduce. The grid is **24 cells**, not "12 or fewer". "About 180 clean days" is enough only for H = 7 (H = 14 needs 364, H = 30 needs 780). | Gate wording and dates in the SPEC (V-11 to V-16). |
| BC-24 | Calibration simulation results (TikTok weight, drift, out-of-sample return, IC, t) | NOT REPRODUCIBLE | Partial inputs (25 seeds, 360 days, N = 100, t with 5 df, about 5.5% daily volatility, rho 0.60, a meme bubble on days 90 to 180). | Reference only; never an acceptance number. |
| BC-25 | Matcher writes `cache/attention/daily/{date}.parquet` | PARTLY | The repo stores one parquet per source and coin plus evidence sidecars; `_facts/` already holds append-only daily events. | A derived, rebuildable daily table; stores and evidence stay canonical. |
| BC-26 | New Windows tasks `mysite-attention-monid-slot{1..4}` at 04:10, 05:10, 06:10, 07:10 CET | CONFLICTS with direction | `register-tasks.ps1` is retiring separate tasks in favour of supervisor datasets. | Slots run inside the supervisor (Decisions handed to PLAN). |
| BC-27 | Convert `mysite_collector` into the new collector | Owner's call | The collector is off by the owner's choice; D-36 keeps Reddit and X behind it; D-32 moved Reddit to the live identity route **only**, so a Monid route is a new owner decision. | Q6. |
| BC-28 | `GET /api/narrative/calibration` | Feasible | Must sit in a registered router and avoid the words "triggered" and "confirmed" in the narrative package. | AC-14 and AC-17. |
| BC-29 | 180 clean non-backfilled days available for the 18-04-27 review | **CONTRADICTED** for new sources; nearly true for D-24 data | New sources starting late December 2026 reach 182 clean days around 2027-06-21. D-24 data reach T_eff 26 at H = 7 on 2027-04-23 if continuous (V-15). | Re-dated milestones (SPEC B12). |
| BC-30 | Telegram: 50 public channels through `t.me/s/`, 1 call per 2 s, ceiling 1,500/day | UNVERIFIED [BP] | No provider documentation; Telegram terms apply. | Probe P-02; terms gate. |
| BC-31 | Discourse 200/min and 50 per 10 s per IP; HN 10,000/hour; GDELT 1 per 5 s and may throttle with HTTP 200 plain text | UNVERIFIED [BP] | Not rechecked. | Content-type check on every response; probes. |
| BC-32 | Today's formula turns 0.5 to 2.0 messages into +300% | VERIFIED [MATH] | With k = 5 the same pair reads +27.3%. | V-04. |
| BC-33 | Phase evidence: DEX information share 6.73 to 18.06%; funding explains 12.5% of 7-day price variation (p = 1.91e-115); Snapshot proposals down 71% to 209; Farcaster about 4,360 Power Badge DAU; Bluesky MAU 10.4M (-27%); Haase et al. | UNVERIFIED [BP] | Academic and industry figures. | They justify the prior; calibration, not these figures, decides weights. |
| BC-34 | Not usable: CryptoCompare Free, CryptoPanic API, Stocktwits, Santiment (30-day lag), Discord | UNVERIFIED [BP] | Consistent with the $0 rule and terms. | Out of scope. |
| BC-35 | Rollout in 6 weeks | Optimistic [INF] | D-26 requires the full lane per slice with independent review and EVL gates. | Phases, not week numbers (SPEC In Scope). |

---

## R3. Source integration sheets

One sheet per source. "Voice" means one independent poster; the breadth gate (B_min) counts distinct voices in the recent 7 days. "Not applicable" means the coin has no object at that source (no perp market, no DEX token, no repo), which is a fact about the coin and never counts as missing or as 0. Proposed source ids may be renamed in PLAN; `perp_positioning` is already a dataset id, so the perp slot needs another name.

### S-01 Telegram channels (proposed id `telegram_channels`)
- **Funnel**: phase 3 (curated communities). v4 weight 16, early gate.
- **Scored value**: A_eff per coin-day over the curated channels, with voice = channel (broadcast channels have one author, the channel). Views and reactions are stored as context; a view-weighted variant is a calibration candidate, not the prior.
- **Breadth**: B_min 8 channels (blueprint). With 50 channels that is 16% of the list; the share of coins blocked by this gate must be reported (risk K-06).
- **Calls**: 50 channels x 2 pages x 20 messages = 100 requests/day at 1 request per 2 s (about 200 s). Blueprint ceiling 1,500/day [BP].
- **Transport**: the public web preview `t.me/s/<channel>` with `?before=<id>` paging. Never the Bot API: `api.telegram.org` may appear only in `telegram_notifier.py` (guard 3). The page parser must use what the API already has: the scraping toolkit is off limits to API code (guard 14). Requests carry the one honest User-Agent (guard 13); no browser user agent, no evasion.
- **History**: backfillable by paging back with `?before=`, flagged `backfilled`.
- **Zero rule**: a coin-day is 0 only when every listed channel was read back past the start of that UTC day (the "window start reached" rule of `density`) and the pass canary returned posts; otherwise missing. Per-channel coverage is recorded like `_meta/_completeness`.
- **Failure**: HTTP errors or layout drift put the source in quarantine and open its breaker; a channel that disappears is reported, not silently dropped.
- **Terms and privacy**: Telegram terms apply; store channel ids (public), hashed voices, counts and message ids, never message text after matching.
- **Probe**: P-02 (layout, paging, rate behaviour).

### S-02 DexScreener (proposed id `dex_activity`)
- **Funnel**: phase 2 (on-chain order flow). v4 weight 14, early gate.
- **Scored value**: 24-hour DEX transaction count (buys + sells) summed over the coin's mapped pools, at a fixed snapshot time.
- **Thin-activity gate** (proposed, the counterpart of B_min): a coin with fewer than 50 transactions a day in the recent window is shown but never votes; pools below a liquidity floor (proposed USD 50,000) are ignored.
- **Context facts** (never scored): buy share buys/(buys + sells), DEX versus CEX volume share, `liquidity.usd` growth.
- **Calls**: about 11 calls of up to 30 addresses (per chain) plus 1 for trending metas. Limits: 60/min confirmed for metas and boosts; `/tokens/v1` limit unconfirmed (BC-10).
- **Mapping**: coin to (chain, contract address) from CoinGecko `/coins/list?include_platform=true`, pinned in a map file like `defillama_map.json` and owner-reviewable. Native-chain coins without a contract (for example BTC, XRP) are not applicable.
- **History**: none. Forward-only from the first snapshot.
- **Snapshot rule (revised in v2)**: the number is the 24 hours ending at the snapshot time and is stored with that end time; it is never presented as a closed UTC day (AD-2 of the perp module). A point counts for the change rule only when it lies a whole number of days, within a tolerance (proposed 90 minutes), after the previous counted point; otherwise it is kept as context and the day is missing, never shifted (G-10). This uses durations only, so it passes the fixed-hour guard (guard 13, G-37), and it does not need the PC to be awake at 00:00 UTC (K-21).
- **Fallback**: GeckoTerminal [BP], behind its own switch.
- **Probe**: P-05.

### S-03 Perp open interest (proposed id `perp_oi`; Hyperliquid and Binance)
- **Funnel**: phase 2 (derivatives micro-structure). v4 weight 12, early gate.
- **Scored value**: open interest notional in USD per venue, then the sub-weighted mean of each venue's own change, rescaled over the venues with data (the exchange_activity rule; never summed OI). Proposed sub-weights 50/50 (owner, Q3c).
- **Context facts** (never scored): funding rate, taker buy/sell ratio, account long/short ratio. The blueprint's reading "rising OI with moderate funding and a rising taker ratio" combines facts into a judgement, so it stays three separate numbers (D-2).
- **Calls**: Hyperliquid `metaAndAssetCtxs` once a day for every listed coin (weight 20 of 1,200/min). Binance: 1 exchange-info call plus about 150 coins x 2 endpoints (OI statistics at period 1d, taker ratio), inside **1,000 requests per 5 minutes** (BC-11), reading `X-MBX-USED-WEIGHT-1m`; HTTP 418 or 429 stops the source for the day.
- **History**: Binance REST gives the last month only; `data.binance.vision` metrics archives go back years (the perp collector already reads them for BTC and ETH with zip limits). Hyperliquid OI is forward-only.
- **Snapshot rule**: Hyperliquid contexts are rolling values: same spacing rule as S-02. Binance OI statistics at period 1d are closed UTC days and are stored by their own date.
- **Not applicable**: coins with no perp market on either venue.
- **Boundary**: attention perp data is written to the attention store, never to the perp cache; it stays local; no PERP-section wording leaks into /narrative (D-33).
- **Probe**: P-06.

### S-04 CEX spot activity (existing id `exchange_activity`)
- **Funnel**: phase 4 (confirmation). v4 weight 10, not early.
- **Today**: Binance, Coinbase, Kraken spot plus Hyperliquid volume, sub-weights 40/25/15/20; CoinGecko volume fallback counts for coverage only.
- **Gap**: Hyperliquid is a perp venue (BC-22). With S-03 in v4, Hyperliquid volume can move into S-03's context facts and the spot slot becomes 3 venues (rescaled 40/25/15 gives 50/31.25/18.75), or stay as today (Q3b).
- **Snapshot rule** for Hyperliquid volume: today it stores the rolling 24 hours as the previous UTC day (G-10). Hyperliquid daily candles (`candleSnapshot`) give closed daily volume and are backfillable [REPO data-source catalog]; prefer them.

### S-05 DefiLlama (existing id `defillama`)
- **Funnel**: phase 2 (on-chain fundamentals). v4 weight 8, early gate.
- **Today**: daily fees in USD per coin by CoinGecko id; the candidate with the most fees over 30 days wins and is pinned in `defillama_map.json`; full history from `totalDataChart` (backfillable); "no protocol" is a fact, not an outage.
- **Blueprint extras**: `/overview/fees`, `/overview/dexs`, `/stablecoins`. `/stablecoins` is already fetched by the regime dataset `defillama_stablecoins`. DEX volume per protocol can be a context fact. A 402 answer means a Pro endpoint and must stop that call, not retry.
- **Not applicable**: coins with no protocol or chain at DefiLlama.

### S-06 GitHub human developers (existing id `github_dev`, weight 0 today)
- **Funnel**: phase 1 (developer origin). v4 weight 8, early gate.
- **Scored value**: unique human developers who committed to the coin's mapped repos over a rolling 28 days. Excluded: bots (logins ending in `[bot]`, known CI accounts), forks, token-list and data-only repos.
- **Mapping**: coin to repos from the open Electric Capital taxonomy (`electric-capital/open-dev-data`), pinned in a map file and owner-reviewable.
- **Calls**: 15 repos per aliased GraphQL query, about 10 queries/day; `rateLimit` read on every query (BC-13). Needs a free personal access token, read-only, public repos only, stored with the other DPAPI keys.
- **History**: backfillable from commit history; flagged `backfilled`.
- **Not applicable**: coins with no mapped repo.
- **Note**: a rolling 28-day count changes slowly and lags; the 7-day versus window change is still defined, but calibration should test it.

### S-07 Forums, newsletters, news and Hacker News (proposed id `news_gov`)
- **Funnel**: phase 1 for governance forums, phase 3 for research media. v4 weight 8, early gate.
- **Feeds**: 15 news RSS, 40 Substack or Paragraph newsletters, 15 Discourse forums (`/latest.json`), Hacker News search. About 80 requests/day. Optional GDELT and Bluesky stay off.
- **Voice**: the outlet for RSS and newsletters, the forum user for Discourse, the user for Hacker News. B_min 3 (blueprint).
- **Response checks**: every response is checked for content type and shape; GDELT can answer throttling with HTTP 200 plain text, Wikimedia with "ratelimited" in a 200 body; both read as failures, not as data.
- **History**: Hacker News and Discourse can page back by date; RSS usually cannot. Mixed history means per-feed coverage records.
- **Zero rule**: as S-01, per feed.

### S-08 Reddit (existing id `reddit`; new method `reddit_monid`)
- **Funnel**: phase 4 (mid-funnel). v4 weight 6, not early.
- **Transport**: Monid Free `/free/reddit/subreddit-posts`: 25 subreddits x 2 pages = 50 calls/day in 2 slots of 25 (or 22 subreddits in one slot of 44, see G-35). No Arctic Shift fallback: archive search paths are banned in Reddit modules (BC-04, guard 12). Added as a new method in `source_impl.reddit`, so one window never mixes methods (existing AC14 rule). A new `reddit_*` module is scanned by guard 12 and needs a named, narrow HTTP exemption; if Monid's URL contains `/api/v1/`, the guard's Reddit-endpoint pattern would flag it (probe P-01).
- **Voice**: author, stored as the existing HMAC hash with the out-of-repo salt (`reddit_items.py`), never under an `author` or `username` key (guard 12). B_min 8.
- **Dates**: Reddit's public Data API closes in March 2027 (BC-02), 83 days from today. Third-party routes may end with it. The source must be able to end cleanly: its weight rescales away and the sources panel says "ended" (AC-19).
- **Switch**: today Reddit sits behind the collector switch that the owner turned off (D-36). Moving it to a new route is the owner's choice (Q6).

### S-09 Google Trends (existing id `trends`)
- **Funnel**: phase 5 (late, search). v4 weight 5, search group with Wikipedia.
- **Keep**: one approved keyword per coin (D-30), the T203 budget (780 s), spacing 3 s plus jitter, backoff 30/60/120 s, breaker after 3, retry cap 20, and the partial-hour fix of the narrative proxies.
- **Do not batch** 4 coins with an anchor (BC-06): it changes each coin's scale.
- **Rotation** only beyond about 150 coins: a 2-day rotation at N = 300 needs 38 pulls/day.

### S-10 YouTube channels (proposed id `youtube_channels`)
- **Funnel**: phase 5 (late, retail video). v4 weight 3, video group with TikTok.
- **Calls**: 80 `playlistItems.list` calls (a channel id `UC...` maps to its uploads playlist `UU...`) plus 10 `videos.list` calls = 90 units of 10,000 per day. Never `search.list` (100/day cap, BC-08).
- **Voice**: channel. B_min 3. Context: views.
- **History**: the uploads playlist pages back by date.
- **Key**: YouTube Data API key in the DPAPI key store; dataset is credential-gated.
- **Terms**: YouTube API Services terms include storage and refresh rules for API data; the owner reads them before the switch goes on (P-09).

### S-11 TikTok rotated search (proposed id `tiktok_rotated`)
- **Funnel**: phase 5. v4 weight 2, video group.
- **Calls**: Monid TikTok search, rotated over the universe: 100/day for N <= 100 (1-day cycle), 75/day for N = 150 (2-day cycle), 100/day for N = 200 (2-day cycle), 100/day for N = 300 (3-day cycle).
- **Rotation**: a coin is measured every 2 or 3 days; the change rule must use the X-style rotation mode (newest point against the mean of the previous points) or the coin is missing on unmeasured days, never 0.
- **Voice**: creator, hashed. B_min 3 (proposed).

### S-12 Farcaster (proposed id `farcaster`)
- **Funnel**: phase 1/3 (builder channels). v4 weight 4, early gate.
- **Calls**: 20 channels x 3 pages = 60/day through Neynar (600 RPM). Free-plan scope is in doubt (BC-09); hub fallback (Snapchain) [BP].
- **Voice**: fid. B_min 8 (proposed, like Reddit).
- **History**: channel feeds page back by cursor.

### S-13 Wikipedia (existing id `wikipedia`)
- **Funnel**: phase 5. v4 weight 4, search group.
- **State**: already live with an identifying User-Agent (BC-07). About 150 calls/day.

### S-14 CoinGecko (existing, not weighted)
- Universe snapshot (120 rows), categories and the volume fallback. 2 calls/day plus trending. Keep `fallback_coverage_only`.

### S-15 X search (existing id `xsearch`)
- Weight 0 in v4 (parked, BC-01). Stays readable for older versions.

---

## R4. Gap register: where the blueprint and the repo disagree

Severity: **H** blocks a correct result or a milestone, **M** changes a design choice, **L** is cleanup.

| Id | Sev | Gap | Evidence | Resolution proposed in the SPEC |
|---|---|---|---|---|
| G-01 | H | The blueprint starts from weights v2; the site runs v3 (v2 weights plus `fallback_coverage_only`). | R1.1, BC-20 | v4 keeps the fallback rule; v3 moves into `weights_history`. |
| G-02 | H | At v4 go-live only existing sources pass the 90-point gate: covered weight is at most 27 (DeFi, L1 and L2 coins with Trends), 19 (other coins with Trends) or 14 (coins without a Trends keyword), all below the floor of 30. No coin can trigger until new early sources mature. | V-17 | v4 runs in shadow first, with a readiness report; the owner switches. |
| G-03 | H | New sources face the live 90-point gate, so a forward-only source started in late December 2026 counts only from about 2027-03-21. | R1.2, V-18 | Backfill where the provider has history; owner choice on a per-source gate (Q4). |
| G-04 | H | Gate 3 (T_eff >= 26) cannot be met on 18-04-27 for new sources, and needs 364 days at H = 14 and 780 days at H = 30. | V-13, V-15 | Diagnostics-only until each horizon's date; milestones re-dated. |
| G-05 | H | The grid named "12 or fewer" is 3 x 2 x 2 x 2 = 24 cells. | V-12 | All 24 counted in the trial register, or a two-stage design of 6 + 4 = 10 cells; both counted in M. |
| G-06 | M | The stress test uses a rising threshold of +35% (grid 25 or 35); the site uses 10% for every source. | BC-17, R1.1 | Per-source threshold, versioned; new stream sources start at 35 (Q5). |
| G-07 | H | Adding k = 5 to every source would change existing numbers: Trends index 2 to 10 reads +400% today and +114.3% with k = 5. | V-06 | Per-source k; default 0 keeps every existing number identical. |
| G-08 | M | DefiLlama is fees, not TVL. | BC-21 | Keep fees; bulk endpoints optional. |
| G-09 | M | The spot slot's fourth venue (Hyperliquid) is a perp venue. | BC-22 | Q3b. |
| G-10 | M | Hyperliquid volume in attention dates a rolling 24 hours as the previous UTC day; the perp module forbids that (AD-2). | R1.8 | Rolling numbers keep their own end time and are never shown as a closed day; a spacing rule decides which points count (S-02); closed daily candles where they exist. |
| G-11 | M | `perp_positioning` is already a dataset id (domain perp). The perp module is BTC/ETH only and local-only, and D-33 confines stance words to /perp. | R1.6, R1.8 | New id `perp_oi`; reuse the transport and archive readers; write only to the attention store. |
| G-12 | M | Budgets are one tumbling window per key, not UTC-aligned. Monid needs a UTC-day cap and an hourly cap; Binance futures data needs 1,000 per 5 minutes. | R1.6, BC-03, BC-11 | A rolling-window ledger (any 60 minutes, any 5 minutes) plus a UTC-day counter. |
| G-13 | M | The blueprint adds four Windows tasks; the repo is retiring separate tasks. | BC-26 | Slots scheduled by the supervisor. |
| G-14 | M | Reddit sits behind the collector switch the owner turned off. | R1.4, D-36 | Q6. |
| G-15 | H | `known_at_time` keeps points that have no evidence row. | R1.2 | Every new store writes an evidence row per point; calibration refuses a series without evidence. |
| G-16 | M | No universe-wide daily price archive and only 14 universe snapshots: calibration labels and point-in-time membership are not stored. | R1.7 | Frozen snapshot rows give point-in-time membership; a daily close archive for every scored coin and BTC becomes a requirement. |
| G-17 | M | Mindshare uses 5 keyword narratives, Discovery 11 coin narratives. | R1.5 | Q1. |
| G-18 | M | `early_vs_late_ratio` as a ratio of percentage changes is unstable (40% over 0.1% reads 400; over -2% reads -20). | V-09 | A log-ratio of growth factors. |
| G-19 | M | Bucket names such as "strongly run up" read as trend tags (D-2). | R1.10 | Numeric ranges only (Q8). |
| G-20 | L | The "Wikimedia User-Agent fix" is already done. | BC-07 | Verify only. |
| G-21 | M | Trends batching conflicts with D-30 and with the site's own run history. | BC-06 | Q7. |
| G-22 | M | A Telegram adapter must not contain `api.telegram.org`. | R1.10 | Web preview only. |
| G-23 | M | New files may not use `cache.CACHE_ROOT` or `Path(__file__).resolve().parents[...]`. Existing attention modules do (allowlisted). | R1.10 | New code uses `cache.cache_root()`; tests redirect through the `isolated_cache` fixture, which both paths follow. |
| G-24 | M | The narrative package may not contain "triggered" or "confirmed". | R1.10 | Calibration and mindshare field names avoid both words. |
| G-25 | L | `fetch_side: github` is obsolete since D-36. | R1.6 | v4 config drops or rewrites it. |
| G-26 | M | The Reddit RSS stream transport is dead; the identity route is parked. | D-32 | New method `reddit_monid` (if Q6 allows). |
| G-27 | L | DexScreener limit: repo catalog about 60/min, blueprint 300/min. | BC-10 | Design at 60/min. |
| G-28 | M | Neynar free-plan scope conflict. | BC-09 | Probe P-07; hub fallback. |
| G-29 | M | Binance futures-data has its own 1,000 requests per 5 minutes limit. | BC-11 | Budget key per limit. |
| G-30 | M | Binance REST OI history is 1 month; the archive reader maps only BTC and ETH. | BC-11, R1.8 | Extend the market map for attention backfill. |
| G-31 | M | With voice = channel and 50 channels, B_min 8 asks 16% of all channels to mention a coin. | S-01 | Report the blocked share; grid tests 5, 8 and 12. |
| G-32 | L | The blueprint's web guard command names `lib/__tests__/freshness-coverage-guard.test.ts`. | R1.10 guard 16 | **Resolved in v2**: the file exists and is the web half of the freshness guards. |
| G-33 | M | TikTok rotation measures a coin every 2 or 3 days; the 7-day mean rule assumes daily points. | S-11 | Rotation-mode change rule (like X) or missing days. |
| G-34 | L | The matcher's daily output (`cache/attention/daily/{date}.parquet`) duplicates what stores and evidence hold. | BC-25 | Derived and rebuildable; never the source of truth. |
| G-35 | H | **Where keyed sources run.** Attention keys may be loaded only by the 07:40 launcher, step by step (guard 15). Monid needs more than one hourly slot (Reddit 50 calls against a cap of 45 an hour; TikTok up to 100 a day), and one launcher run cannot spread calls over hours without running past the 08:00 digest. In-API supervisor datasets cannot read attention keys today. | R1.6, R1.10, BC-03 | Owner choice (Q12): a separate key file for the stream sources, loaded by the API launcher so the supervisor can run hourly slots (recommended), or all keys stay in the morning launcher and Monid fits one slot (Reddit 22 subreddits x 2 pages = 44 calls; TikTok off). |
| G-36 | L | The launcher's source sets are pinned by a deploy-shape test. | R1.10 guard 15 | New sets update the pin on purpose, in the same change. |
| G-37 | M | Pure collector modules may not read an hour of the day; the version 1 rule "a snapshot taken between 00:00 and 01:00 UTC" would need one. | R1.10 guard 13 | The spacing rule of S-02 uses durations only. |
| G-38 | M | Arctic Shift search paths are banned in Reddit modules. | BC-04, guard 12 | No Arctic Shift fallback unless the owner lifts the guard (Q6). |
| G-39 | L | Stored rows may not carry `author` or `username` keys in Reddit and browser modules; the matcher's voice ids are author-like. | Guard 12 | Store salted hashes under a neutral key, in every new source (not only Reddit). |
| G-40 | M | The Narrative e2e pins the sources summary text ("Sources: 2 of 7 live, 35 of 100 weight") and drives Discovery states through routed responses. | R10 | Routed fixtures and pinned strings are updated on purpose with v4, and the new states get routed bodies. |
| G-41 | M | The web chart guard lists chart files by name; a new chart file is not checked until it is added. | Guard 16 | Every new chart is added to the list in the change that creates it (or the list becomes a glob, I-09). |
| G-42 | M | A test inside the blast radius (`test_sources_finish_status`) already fails on the owner PC. | R1.11 | Record the baseline per file before the first change, so a new failure in the same file is not hidden. |
| G-43 | L | The supervisor budget test is named "rolling 24h" but pins one tumbling window per key. | R1.6 | New rolling-window ledgers get their own tests and names; the existing budget behaviour stays as it is. |
| G-44 | M | The frozen record of day D is taken in launcher step 1, before Trends, exchange volume, Hyperliquid volume and Reddit write their newest points; those sources are frozen one day staler than the live page shows later that morning. With eight more sources this would hold most v4 weight a day back. | R1.6 | Freeze once, after the last collection step, and record the newest date used per source. |
| G-45 | M | D-2 bans signal-agreement views, confidence badges and narrative state labels. The blueprint's participation breadth (how many source groups rise together) and funnel phases (early versus late) could read as exactly that if they were labelled. | R1.10 item 7, D-2 | Both stay plain counts and numbers next to the existing rising weight: no badge, no label such as "broad" or "early phase", no ranking by them. |

---

## R5. Formulas, made precise (requirement level; final names in PLAN)

**F-1 Source change (existing, unchanged for existing sources).**
`change = ((mean_recent + k) / (mean_base + k) - 1) x 100`, with `mean_recent` over the last 7 points, `mean_base` over the `window` days before them, anchored to the source's newest point (lag <= 3 days), `None` when `mean_base + k <= 0`. **k is per source**: 0 for trends, wikipedia, exchange_activity, defillama, perp_oi and dex_activity (so their numbers stay what they are today); 5 for voice-count sources (telegram_channels, reddit, news_gov, youtube_channels, tiktok_rotated, farcaster) and for github_dev, in A_eff units. k = 0 reproduces today's formula exactly.

**F-2 Effective attention.** For a coin-day at a voice source: `U` = distinct voices with at least one matched mention that day; `C3` = share of the coin's matched mentions written by its three most active voices, computed **before** the 3-posts-per-author cap (the cap would hide the concentration C3 is meant to see); `A_eff = U x (1 - C3)`. With 3 or fewer voices, C3 = 1 and A_eff = 0, which is a measured value (not missing) and is always below the breadth gate.

**F-3 Breadth gate.** Distinct voices over the recent 7 days < B_min (8 for telegram_channels, reddit, farcaster; 3 for youtube_channels, news_gov, tiktok_rotated) gives state `low breadth`: the change is shown, but the source adds nothing to covered or rising weight. DEX uses the proposed thin-activity gate (fewer than 50 transactions a day).

**F-4 Rising.** `change >= threshold(source)`, threshold 10 for existing sources and, if the owner accepts Q5, 35 for the new voice sources.

**F-5 Covered, rising, trigger (existing rule, more sources).** As R1.1, with groups search = trends + wikipedia and video = youtube_channels + tiktok_rotated, and early sources = the seven phase 1 to 3 slots. Not-applicable and low-breadth sources are excluded from covered weight. `fallback_coverage_only` stays.

**F-6 Fractional mindshare (per source, per day).** For each coin `a = A_eff / M` where M is the number of narratives the coin belongs to; narrative share `S_n = sum(a over the narrative's coins) / sum(a over all coins)`. Across sources: skip-missing mean of `S_n`, renormalised so the shares sum to 100%.

**F-7 Capital-neutral mindshare.** `B_n = mean(ln(1 + A_eff))` over the narrative's coins with state ok; `S_n = B_n / sum(B)`; same cross-source rule.

**F-8 Matched cohort.** A change between day d0 and d1 uses only coins with state ok on both days. A coin that joins or leaves changes the level, never the change.

**F-9 Participation breadth.** Number of independent source groups (a group counts once) that are rising for the coin or narrative. **Coverage ratio** = coins with state ok / coins in the narrative.

**F-10 Early versus late.** `E` = covered-weighted mean change over phase 1 to 3 sources, `L` = the same over phase 5 sources; `early_vs_late = ln(1 + E/100) - ln(1 + L/100)`; missing when either side has no covered source. Positive means the early side grew faster.

**F-11 Prior 7-day excess return versus BTC.** `ln(close_t / close_t-7) - ln(btc_t / btc_t-7)` on closed UTC daily bars, shown as the number and its numeric range (<= +5%, +5% to +20%, > +20%), never as a named bucket.

**F-12 Calibration objective.** `max (1/T) sum IC_t - (lambda(T_eff) / 2) ||w - w0||^2` subject to `0 <= w_i <= 0.35` and `sum w = 1`, with `T_eff = T_train / H` and `lambda = lambda0 / sqrt(T_eff / 12)`; `w0` is the owner-approved prior. Embargo `max(7, ceil(0.01 T))` days; ranking and winsorising inside each training fold only; Newey-West standard errors with lag H - 1; circular block bootstrap with block length H.

---

## R6. Golden vectors and verified maths

All values recomputed [MATH] unless marked.

| Id | Case | Inputs | Expected | Source |
|---|---|---|---|---|
| V-01 | Real breakout | U 10 to 34, C3 0.20 to 0.12, k 5 | A_eff 8.00 to 29.92; change +168.62% | Figure +169% |
| V-02 | Quiet coin | A_eff 0 to 0.2, k 5 | +4.00%; low breadth (fewer than 8 voices) | Figure +4% |
| V-03 | Bot raid | A_eff 5.6 to 0.6, k 5 | -47.17%; low breadth | Figure -47% |
| V-04 | Raw small numbers | 0.5 to 2.0 | k 0: +300.00%; k 5: +27.27% (below 35%) | Blueprint text |
| V-05 | Large cap and late retail | Figure gives U only (360 to 460; 32 to 290) | Not reproducible: C3 0.05 both gives +27.38%; C3 0.10 both gives +686.98% (figure +46% and +788%) | Tests assert the rule, not the figure |
| V-06 | k on existing sources | Trends 2 to 10; Wikipedia 1,200 to 1,500; volume 5e7 to 6e7 | k 0: +400.00 / +25.00 / +20.00; k 5: +114.29 / +24.90 / +20.00 | Why k defaults to 0 |
| V-07 | Thresholds with k 5 | base A_eff 0 | recent A_eff >= 1.75 reaches +35%; >= 0.5 reaches +10% | |
| V-08 | Mindshare views | Narratives L1 {A, B, C}, AI {C, D}, MEME {E}; A_eff A 100, B 50, C 30, D 20, E 10 | Raw sum 75.00 / 20.83 / 4.17; fractional 78.57 / 16.67 / 4.76; capital-neutral 41.47 / 33.63 / 24.90 (B_n 3.9936 / 3.2393 / 2.3979) | Own fixture for Panel B's property |
| V-09 | Early versus late | E +40, L +5 / -2 / +0.1; E -10, L +20 | log-ratio +0.2877 / +0.3567 / +0.3355; -0.2877. Plain ratio 8 / -20 / 400 / -0.5 | G-18 |
| V-10 | Matched cohort | AI: 6 coins at 10 on both days; coin G joins on day 2 at 4.206 | naive +7.01%; matched 0.00% | Figure C2 |
| V-11 | Noise curve | Expected max of M independent N(0,1) statistics (Bailey and Lopez de Prado approximation) | M 1 / 5 / 10 / 12 / 24 / 25 / 50 / 100 / 500 / 1000: 0.0000 / 1.1926 / 1.5746 / 1.6648 / 1.9798 / 1.9971 / 2.2763 / 2.5306 / 3.0525 / 3.2551. Crosses 1.96 at M = 23 and 3.00 at M = 421 | Figure: 1.19 / 1.57 / 2.00 / 2.28 / 2.53 / 3.05 |
| V-12 | Grid size | B_min {5, 8, 12} x k {3, 5} x rising {25, 35} x trigger {50, 60} | 24 cells; expected best t under no signal about 1.98 | G-05 |
| V-13 | Clean days per horizon | T_eff >= 26 | H 3 / 7 / 14 / 30 need 78 / 182 / 364 / 780 days; at 180 days lambda / lambda0 = 0.447 / 0.683 / 0.966 / 1.414 | G-04 |
| V-14 | Overlapping labels | lag-1 correlation of overlapping H-day sums | (H-1)/H: H 3 / 7 / 14 / 20 / 30 = 0.667 / 0.857 / 0.929 / 0.950 / 0.967; AR(1) phi 0.1, H 20 by simulation 0.957 | Blueprint 0.955 |
| V-15 | D-24 data readiness | Snapshots from 2026-10-17, continuous, no purge | On 2027-04-18: 184 snapshot days; label-mature days H 3 / 7 / 14 / 30 = 181 / 177 / 170 / 154; T_eff 60.3 / 25.3 / 12.1 / 5.1. First date with T_eff >= 26: H 3 2027-01-05, H 7 2027-04-23, H 14 2027-10-29, H 30 2029-01-03 | BC-29 |
| V-16 | Embargo | max(7, ceil(0.01 T)) | 7 days for every T up to 700; 10 at T = 1,000 | |
| V-17 | v4 covered weight at go-live | Only sources with 90+ points: exchange_activity 10, defillama 8, trends 5, wikipedia 4 | DeFi/L1/L2 coin with Trends 27; other coin with Trends 19; coin without Trends 14 (floor 30). Adding perp 12 gives 31, DEX 14 gives 33, Telegram 16 gives 35 | G-02 |
| V-18 | Days to the 90-point gate | Start 2026-12-09 / 2026-12-22 / 2027-01-05 | 90th point 2027-03-08 / 2027-03-21 / 2027-04-04; 30th point 2027-01-07 / 2027-01-20 / 2027-02-03; 182 clean days end 2027-06-08 / 2027-06-21 / 2027-07-05 (+7 days for H = 7 labels) | G-03 |
| V-19 | Perp slot | Binance OI 100M to 130M, Hyperliquid 20M to 22M | per venue +30% and +10%; sub-weights 50/50 gives +20.00%, 60/40 gives +22.00%; Hyperliquid missing gives +30.00%; summing OI (forbidden) would read +26.67% | Exchange-slot rule |
| V-20 | v2 weights normalised | v2 sum 90 | trends 27.8, reddit 22.2, xsearch 16.7, exchange 16.7, wikipedia 11.1, defillama 5.6; reddit + xsearch 38.9; trends + wikipedia 38.9 | BC-19 |

---

## R7. Coverage and timeline

### R7.1 Covered weight per coin type under v4 [MATH]

| Coin type | Sources that can be ok on day 1 | Covered | After new sources mature |
|---|---|---|---|
| DeFi, L1 or L2 coin with a Trends keyword | exchange_activity 10, defillama 8, trends 5, wikipedia 4 | 27 | + perp 12, DEX 14, Telegram 16, news 8, GitHub 8, Farcaster 4, Reddit 6, video 5 = up to 100 |
| Other coin with a Trends keyword | exchange_activity 10, trends 5, wikipedia 4 | 19 | up to 92 (no DefiLlama) |
| Coin without an approved Trends keyword (D-30) | exchange_activity 10, wikipedia 4 | 14 | up to 87 |
| Coin with only the CoinGecko volume fallback | covered 10, but it never votes | 10 to 27 | as above |

### R7.2 Milestones re-dated [MATH, based on D-24 and V-13 to V-18]

| Date | Blueprint said | What the data allows |
|---|---|---|
| 2027-01-18 (D-24 first reminder) | Diagnostic baseline | Diagnostics only: 94 snapshot days; T_eff at H = 7 about 12. Coverage, low-breadth shares, rotation health. |
| March 2027 | Reddit closes | Reddit weight rescales away; "ended" state. |
| 2027-04-18 (D-24 second reminder) | First weight review | H = 3 calibratable on D-24 data (T_eff 60); H = 7 just short (25.3; passes 2027-04-23 if no gaps). New sources: diagnostics only. |
| About 2027-06-21 to 2027-06-28 | (not stated) | First H = 7 calibration that includes sources started on 2026-12-22. |
| 2027-10-29 | (not stated) | First H = 14 calibration on D-24 data. |
| 2029-01-03 | (not stated) | First H = 30 calibration on D-24 data. |

Caveats: the counts assume no missing snapshot days. v3 has been live since 2026-10-27, so v3-only data on 2027-04-18 is 174 days. The collector pause since early November means the D-24 records hold mostly Trends, Wikipedia, exchange and DefiLlama inputs.

---

## R8. Quota and budget model

### R8.1 Calls per day by universe size [MATH from the blueprint's rows; limits WEB where verified]

| Provider | N = 100 | N = 150 | N = 200 | N = 300 | Limit | Note |
|---|---|---|---|---|---|---|
| Telegram web preview | 100 | 100 | 100 | 100 | 1 request per 2 s; 1,500/day [BP] | Channel list, not coin count, drives calls |
| Monid (Reddit + TikTok) | 150 | 125 | 150 | 150 | 200/day and 50/hour across Reddit, TikTok and YouTube [WEB] | Slots of at most 45 |
| YouTube Data API | 90 units | 90 | 90 | 90 | 10,000 units/day [WEB] | No search.list |
| Neynar | 60 | 60 | 60 | 60 | 600 RPM [WEB] | Free-plan scope unclear |
| News, forums, newsletters, HN | 80 | 80 | 80 | 80 | Discourse 50 per 10 s per IP [BP] | Content-type checks |
| DefiLlama | 4 bulk + per-coin fees | same | same | same | Keyless; 402 means Pro | Existing per-coin path |
| Hyperliquid | 1 | 1 | 1 | 1 | 1,200 weight/min; call weight 20 [WEB] | |
| DexScreener | about 8 | 11 | about 15 | about 22 | 60/min confirmed for metas; tokens unconfirmed | 30 addresses per call [BP] |
| GitHub GraphQL | about 7 | 10 | about 14 | 20 | 5,000 points/hour; 2,000/min [WEB] | 15 repos per query |
| Binance futures data | 2 + 200 | 2 + 300 | 2 + 400 | 2 + 600 | 1,000 requests per 5 min [WEB] | 2 endpoints per coin |
| Wikimedia | 100 | 150 | 200 | 300 | No fixed number; serial; User-Agent [WEB] | |
| CoinGecko | 2 + trending | same | same | same | about 100/min, 10,000/month [REPO catalog] | |
| Google Trends | about 92 today | about 150 | 100 (2-day rotation) | 150 (2-day rotation) | Undocumented 429s | Site history: 92/day works (BC-06) |

### R8.2 Monid hourly cap: why slot spacing is not enough [MATH, INF]
Slots of at most 45 calls started exactly 60 minutes apart keep any rolling 60 minutes at or below 45 only while each slot's calls are evenly paced. Retries, backoff or a late start shift calls and can put two slots' bursts into one 60-minute span (up to about 90). Monid does not say whether "50/hour" is a clock hour or a rolling hour. The safe rule is a ledger of sent requests checked over **any** 60 minutes (at most 45) and over the UTC day (at most 200 across Reddit, TikTok and any Monid YouTube use), counting every request sent, including empty answers that Monid does not charge.

### R8.3 Daily runtime estimate at N = 150 [INF, per-call times assumed]
Telegram 200 s, YouTube 45 s, Farcaster 30 s, news 80 s, DefiLlama 50 s, Hyperliquid 2 s, DexScreener 12 s, GitHub 20 s, Binance futures 151 s, Wikimedia 75 s, CoinGecko 3 s, Trends 370 s (today's run) = about 1,040 s, **about 17 minutes sequential**, with Monid slots outside the main pass. Blueprint: about 24.1 minutes sequential, under 10 minutes in parallel. The morning pass starts at 07:40 and the Brussels digest goes out at 08:00 (R1.6), so an estimate of about 17 minutes leaves about 3 minutes of slack in a 20-minute window, before any retry or backoff. Either the new sources run outside that window (supervisor datasets in the night, finishing before the snapshot), or the digest waits for the pass. A slow source must never hold up the others: each gets its own time budget and is reported as partial when it runs out (K-10).


---

## R9. Calibration feasibility

The blueprint's lead hypothesis: attention in the early funnel (phases 1 to 3: developers and governance, on-chain and derivatives flow, curated communities and research media) at day t runs ahead of late-funnel attention (phase 5: search, video, retail) and of spot price over t+3 to t+14. Calibration tests that hypothesis on the site's own records and turns it into weight suggestions. This section checks what the repo can support.

### R9.1 Labels

| Label | Definition | Status in the repo |
|---|---|---|
| L-1 forward excess return | `ln(close(t+H) / close(t)) - ln(btc(t+H) / btc(t))` on closed UTC daily bars, H in {3, 7, 14, 30} | **No universe-wide price archive** (G-16). The universe store keeps 14 snapshots without prices; the 1d OHLCV cache covers an unverified share of the universe (R1.7, probe P-10); `btc_1d` exists and is backfillable. |
| L-2 late-funnel attention change | Change of the phase-5 composite (Trends, Wikipedia, YouTube, TikTok) from t to t+H, same formula as F-1 | Derivable from the frozen records once those sources have history; Trends and Wikipedia already do (R1.3). |
| L-3 flag hit | Whether the threshold flag at t is followed by a positive L-1 at t+H | Derivable once L-1 exists. |

Requirement for L-1: a **daily close archive** for every scored coin and BTC, one row per closed UTC day, first write wins, with an evidence row (collected_at, method). Backfill from the same exchange data the 1d cache already uses is allowed and flagged `backfilled`; backfilled closes are fine as labels (prices do not leak attention), but the flag is kept so the report can show it. A missing close gives a **missing** label, never 0 and never -100% (T-19).

### R9.2 Point-in-time universe and survivorship

- Membership on day t comes from the frozen record of day t (R1.3), which lists the coins scored that day. Today's top 100 must never be used for past days.
- A coin that later left the universe stays in the labels for the days it was scored. A coin that was delisted before t+H has a missing label; the report counts such coins per horizon so survivorship bias is visible (K-09).
- Onboarding (D-31) means a coin enters after 14 watching days; calibration uses only days on which the coin was a member and scored.
- *v2.1 note (08-12-26, follow-up directive):* entry becomes a rolling rule (11 of the last 14 days at rank 105 or better, span at least 12 days; follow-up SPEC-B AC-B1), and slice B starts a point-in-time universe record with every coin's daily state; calibration reads it when present (program SPEC PL-17).

### R9.3 Clean days

A coin-day counts as clean when all of these hold:

1. a frozen record exists for that day and window, scored under the weights version of that day (T150 guard);
2. every source value it used has an evidence row and passes `known_at_time` (no backfilled point, collected no later than one day after its date); a series without evidence rows is refused (G-15, T-10);
3. the label's horizon has matured (t + H no later than yesterday) and the label is not missing;
4. the coin had state ok at the sources that enter the tested composite.

`T_eff = T_train / H`. The data gate is `T_eff >= 26` (V-13): 78 clean days at H = 3, 182 at H = 7, 364 at H = 14, 780 at H = 30.

### R9.4 What the data can support, and when [MATH, from V-15 and V-18]

| Date | D-24 records (existing 4 sources, since 17-10-26) | New sources started 22-12-26 |
|---|---|---|
| 18-01-27 (first D-24 reminder) | Diagnostics only (T_eff at H 7 about 12) | Diagnostics only (27 days) |
| 18-04-27 (second D-24 reminder) | H 3 calibratable (T_eff 60.3); H 7 short (25.3, passes on 23-04-27 if no day is missing) | Diagnostics only (117 days, of which up to 90 consumed by the live gate) |
| about 28-06-27 | H 7 | First H 7 calibration that includes them (182 clean days end 21-06-27, plus 7 for labels) |
| 29-10-27 | First H 14 | H 14 needs 364 days: about 28-12-27 |
| 03-01-29 | First H 30 | H 30 needs 780 days |

Two caveats change what the D-24 records can say: the collector pause since early November means those records hold mostly Trends, Wikipedia, exchange volume and DefiLlama, so they can calibrate only those four slots; and records frozen before and after a change of freeze timing (G-44) carry different source lags, so a calibration must not mix them without saying so (Q15).

### R9.5 Method checks [MATH]

- **Folds**: purged walk-forward (or combinatorial purged cross-validation); labels overlapping a test fold are purged (H - 1 days) and an embargo of `max(7, ceil(0.01 T))` days follows each test fold (V-16: 7 days for every T up to 700).
- **Fold-local statistics**: ranking, winsorising and any scaling are fitted inside each training fold only; a statistic fitted on the whole sample is a leak (T-20).
- **Standard errors**: Newey-West with lag H - 1, because overlapping H-day labels are correlated at (H - 1)/H at lag 1 (V-14: 0.857 at H 7).
- **Bootstrap**: circular block bootstrap with block length H for the out-of-sample information coefficient (IC).
- **Multiple testing**: the number of trials M counts every configuration ever run, failed ones included. Under no signal, the best of M trials scores about 1.98 standard errors at M = 24 and 2.53 at M = 100 (V-11, V-12). A deflated Sharpe ratio (DSR) above 0.95 and a Benjamini-Hochberg q below 0.05 are required.
- **Overfitting**: probability of backtest overfitting (PBO) below 0.25 (combinatorially symmetric cross-validation).
- **Objective and shrinkage**: F-12. Weights in [0, 0.35], summing to 1, shrunk toward the owner-approved prior with `lambda = lambda0 / sqrt(T_eff / 12)`; at 180 clean days `lambda / lambda0` is 0.447 / 0.683 / 0.966 / 1.414 for H 3 / 7 / 14 / 30 (V-13).
- **Stability**: a suggested weight moves at most 5 percentage points per quarter per source [BP].
- **Costs** (for the economic sanity check only): 5 bps per side plus slippage of 10 bps for large caps and 50 bps for small caps [BP]. The result is shown as numbers; it is never a trading recommendation (D-2).

### R9.6 Trial register

- Append-only JSON lines in the data root, written with the `daily_facts` pattern (OS lock, fsync, torn-tail tolerant, allowlisted keys, secret-looking names refused) but **never pruned** (daily facts prune after 30 days or more).
- One record per trial: trial id, UTC time, config hash, grid cell, horizon, fold scheme, T, T_eff, IC mean, Newey-West t, DSR, BH q, PBO, outcome (suggestion, diagnostics only, rejected, error) and the hash of the previous record. The hash chain makes an edit or a deleted record detectable (T-21).
- M for the DSR is the number of records, not the number of grid cells.

### R9.7 Shadow profiles

The blueprint asks for four shadow profiles scored daily next to the live one. This research proposes [INF]: (1) the live version, (2) v4 as the prior, (3) the latest calibration candidate, once one exists, (4) an equal-weight reference over the same sources. Each is frozen per day and window like the live record, under its own name, first write wins, and is never served as the live result (T-12).

*v2.1 note (08-12-26):* the follow-up directive names four profiles, `v4_live`, `v4_challenger_bayes`, `v4_equal_weight` and `v4_early_only`, run weekly by an offline calibration job. They map onto this list (live or v4 shadow per Q3, Bayes-shrunk candidate, equal weight) plus an early-sources-only reference; program SPEC PL-9 and PL-10.

### R9.8 What calibration may output

A read-only table per horizon: source, current weight, suggested weight, change in percentage points, gate results 1 to 5, M, T_eff and the date range. Nothing is applied: D-22 and D-24 keep every weight change with the owner, and the T150 guard requires a new version to move the old one into `weights_history` with its last day (Q13).

---

## Library/API Findings

### Provider facts used by the SPEC

| Provider | What is called | Limit and status | Key | History | Probe |
|---|---|---|---|---|---|
| Telegram web preview | `t.me/s/<channel>`, `?before=<id>` | 1 request per 2 s, 1,500 a day [BP, UNVERIFIED] | none | Pages back by message id | P-02 |
| DexScreener | `/tokens/v1/<chain>/<addresses>` (up to 30), trending metas | 60 a minute confirmed for profiles, metas and boosts; tokens limit unconfirmed (BC-10) | none | none (snapshots) | P-05 |
| Binance USD-M futures data | OI statistics (period 1d), taker long/short ratio | 2,400 weight a minute; **1,000 requests per 5 minutes** for futures data; last month only; 418 is an IP ban (BC-11) | none | `data.binance.vision` metrics archives (zip limits in the perp reader) | P-06 |
| Hyperliquid | `metaAndAssetCtxs` (weight 20), `candleSnapshot` | 1,200 weight a minute (BC-12) | none | candles yes; contexts no | P-06 |
| DefiLlama | per-coin fees (existing), `/overview/fees`, `/overview/dexs` | keyless; 402 means a Pro endpoint | none | yes (existing) | - |
| GitHub GraphQL | aliased commit history, 15 repos per query | 5,000 points an hour, 2,000 a minute, `rateLimit` queryable (BC-13) | read-only token | yes (commits) | P-04 |
| News RSS, newsletters, Discourse, Hacker News | feeds, `/latest.json`, search | Discourse 50 per 10 s per IP [BP]; content type must be checked | none | mixed | P-11 |
| Monid Free | Reddit subreddit posts, TikTok search | 200 a day and 50 an hour across Reddit, TikTok and YouTube; 300 a day across all free tools; reset 00:00 UTC; empty answers free (BC-03) | Monid key | short (recent pages) | P-01 |
| YouTube Data API | `playlistItems.list`, `videos.list` (1 unit each) | 10,000 units a day; `search.list` capped at 100 a day (BC-08) | API key | uploads playlist pages back | P-03 |
| Neynar | channel feed | 600 requests a minute (cast search 120), global 1,000; free-plan scope in conflict (BC-09) | API key | cursor paging | P-07 |
| Wikimedia pageviews | per-article daily | no fixed number; identifying User-Agent; serial requests (BC-07) | none | yes (existing) | - |
| CoinGecko | universe, categories, volume fallback | about 100 a minute, 10,000 a month with a Demo key (BC-14) | Demo key | partly | P-08 |
| Google Trends | one keyword per coin (D-30) | undocumented 429s; site history: about 92 a day works (BC-06) | none | yes (existing pulls) | - |

### Client-side libraries and plumbing already in the repo

- **httpx** for every new HTTP client; tests replace the transport with `httpx.MockTransport` (`client_for` in the attention test conftest) and `deny_network` blocks every real connect (`api/tests/network_guard.py`).
- **Pacing and retries**: `http_retry` (Pacer, exponential backoff with jitter, three retries on 429, redaction of keys, tokens, IPs and URLs, a rate-limit circuit that skips the rest without requests) and the perp `transport` (15 s per attempt, 5 attempts, waits 1/2/4/8 s, `Retry-After` up to 10 s, 60 s per request, 8 MiB body cap, injected clock and sleeper).
- **Zip readers**: `binance_bulk` with size caps (8 MiB zip, 64 KiB central directory, 32 MiB member, 10,000 rows, 16 columns); its market map covers BTC and ETH only (G-30).
- **pytrends** pinned at 4.9.2 by the launcher (guard 15).
- **One honest User-Agent**: `HONEST_USER_AGENT = "attention-probe/0.1"` in `web_queries` (guard 13); Wikipedia already sends an identifying User-Agent.
- **No HTML scraping toolkit in the API** (guard 14): the Telegram preview parser uses what the API already depends on; PLAN checks `api/pyproject.toml` for a parser before adding one (a new dependency is an RT4 change).

---

## Test Gap Analysis

R10 Part A. Required by the research exit gate. The testing chain was read from the router (`process/context/tests/all-tests.md`) down to the deeper sources it names that bear on this program: the freshness and guard suite of 06-12-26, the seeded e2e rules, the self-checking seeder pattern (`seed_e2e_cache.py::seed_pairs`, recommended there for the narrative seeder), the Known Gaps list (provider adapters have mocked-failure tests but no real-contract pins; the Hyperliquid adapter's one opt-in integration test has never run against the exchange), the narrative-baskets and LLM onboarding test notes, `operating-instructions.md` (risk tiers RT0 to RT4, test budget), and the test files themselves.

### A1. Harnesses this program extends (existing, with real names)

| Area | File | Tests and helpers to reuse |
|---|---|---|
| Scoring | `analytics/attention/test_discovery.py` | helpers `put_change`, `cfg`, `world`, `gain`, `trig`; `test_rising_boundary_is_ten_percent`, `test_trigger_boundary_at_60_percent_rising_weight`, `test_covered_floor_boundary_30`, `test_unavailable_source_drops_out_and_is_not_zero`, `test_exchange_composite_is_sub_weighted_mean_over_present_exchanges`, `test_raw_volumes_are_never_summed`, `test_lagging_sources_are_anchored_to_their_own_newest_day` |
| Weights | `analytics/attention/test_weights_v2.py` | `score`, `data_for`; `test_search_group_votes_once`, `test_group_threshold_is_half_of_available_group_weight`, `test_early_source_gate`, `test_without_new_keys_scoring_is_v1`, `test_invalid_v2_config_is_rejected` (parameter table), `test_shipped_config_is_v3_with_v1_v2_history`, `test_committed_frozen_snapshots_match_their_days_weights`, `test_history_scores_each_day_with_its_version`, `test_v1_chart_day_unchanged_by_v2_switch` |
| Coverage-only rule | `analytics/attention/test_fallback_coverage_only.py` | `test_fallback_cannot_open_the_early_gate`, `test_committed_frozen_records_are_byte_identical`, rule-boundary guard |
| Wiring and rotation | `analytics/attention/test_discovery_wiring.py` | `test_two_methods_never_spliced`, `test_pc_off_gap_rescales_not_zero`, `test_point_in_time_truncate_recompute_identical`, `test_backfilled_flag_excludable`, `test_rotation_three_points_scores`, `test_rotation_fewer_than_three_points_is_missing` |
| Method cut-over | `analytics/attention/test_discovery_reddit_cutover.py` | `test_live_and_feed_never_mixed_in_a_window`, `test_known_lag_drops_late_live_points_in_build_discovery`, `test_history_flags_the_method_switch` |
| Point in time | `analytics/attention/test_discovery_history_pit.py` | `test_no_look_ahead_over_several_pulls` (seeded), `test_absent_pull_is_missing_not_zero` |
| Frozen records | `analytics/attention/test_signal_snapshots.py` | `test_snapshot_equals_live_result`, `test_changed_config_is_reported_not_written`, `test_snapshot_for_day_d_uses_data_up_to_d_only`, `test_rerun_is_idempotent` |
| Sources panel | `analytics/attention/test_sources.py`, `test_sources_health.py`, `test_sources_finish_status.py` | `test_row_set_is_every_configured_source`, `test_xsearch_is_off_unless_x_live`, `test_paused_source_shows_reason_code_and_end`, `test_budget_spent_idle_until_next_day_is_not_stale`, `test_stale_after_twice_the_expected_gap`, `test_health_reads_files_only_no_network` |
| Zero rule and evidence | `data/attention/test_density.py`, `test_web_evidence.py` | `test_zero_needs_canary_and_low_median`, `test_exact_count_when_window_start_reached`, `test_spike_flag_above_ten_times_median`, `test_dedupe_identical_text_and_three_per_author`, `test_evidence_is_written_before_the_value_and_repairs_a_missing_value`, `test_commit_day_cannot_skip_the_zero_rule`, `test_today_never_stored` |
| Gates | `data/attention/test_registry.py`, `test_store.py` | `test_not_probed_without_record`, `test_probed_short_history`, `test_known_at_time_honours_the_lag_map_for_live_stores`, `test_reader_makes_no_network`, `test_first_observation_wins` |
| Providers | `data/attention/test_exchange_volume.py`, `test_http_retry.py`, `data/test_spot_volume.py` | `test_hyperliquid_forward_single_point`, `test_binance_451_reason_carries_class_and_status_only`, `test_rate_limit_circuit_skips_rest_without_requests`, `test_unlisted_coin_is_not_listed_not_an_outage`, `test_defillama_coin_without_fees_is_no_protocol_not_an_outage` |
| Append-only log | `data/attention/test_daily_facts.py` | `test_torn_tail_is_skipped_and_next_append_starts_clean_line`, `test_concurrent_appends_are_whole_lines`, `test_event_allowlist_and_no_secret_fields` |
| Supervisor | `data/test_supervisor_store.py`, `data/test_freshness_supervisor.py` | `test_reserve_budget_rolling_24h_and_concurrent_contention` (pins a tumbling window, G-43), `test_gap_healing_backfillable_vs_forward_only_permanent_gaps` |
| Telegram | `data/test_telegram_notifier.py` | `test_daily_brussels_morning_digest_dst_safe_and_once_per_day`, `test_hysteresis_dedup_quiet_hours_and_single_recovery_notice`, `test_token_url_and_exception_redaction_and_redirect_refused` |
| Mindshare | `analytics/narrative/test_mindshare.py`, `routers/test_narrative_mindshare.py` | `test_mindshare_golden_shares_sum_to_one`, `test_mindshare_correct_at_15_narratives`, `test_empty_cache_no_sources_available` |
| Routers | `routers/test_discovery.py` | the `wired` fixture (loopback-only network stub), `test_sources_route_shape_and_no_network`, `test_router_discovery_new_fields_present`, `test_payload_is_backward_compatible_with_a_not_tradeable_coin` |
| Guards | `tooling_guards/*` (6 files), `analytics/test_no_narrative_verdict_fields.py`, `test_no_verdict_symbols.py`, `web/lib/__tests__/freshness-coverage-guard.test.ts` | every negative test (planted cases) stays red-on-planted |
| Deploy | `deploy/test_attention_refresh_deploy_shape.py`, `test_deploy_config_shape.py`, `test_live_checkout_safeguards_shape.py`, `scripts/test_ci_workflow.py` | `SOURCE_SETS` pin, `test_attention_keys_isolated_to_the_attention_launcher`, `test_keys_present_but_switch_off_never_runs_reddit_or_x` |
| Web units | `web/components/narrative/__tests__/` (13 files), `web/lib/__tests__/discovery-chart.test.ts`, `source-health.test.ts`, `source-health-finish.test.ts` | DiscoveryTab, DiscoverySourcesPanel, DiscoveryHistoryChart, CollectorStatus, NarrativeTabs, NewCoinsPanel |
| E2E | `web/e2e/narrative.spec.ts`, `api/scripts/seed_e2e_cache.py` (`seed_narrative`), `scripts/test_seed_narrative_fixture.py` | "every state at 375/768/1280 px" with routed bodies; overlap and clipping check; screenshots outside the repo |
| Fakes | attention test conftest, `llm_onboarding_fakes.py`, root conftest | `client_for` (MockTransport), `_no_real_pacing`, fake provider client and fake Telegram API, `isolated_cache`, autouse clearing of Telegram and LLM variables |

### A2. Blast-radius files with no test coverage today

All new parts have no tests yet: the 8 collectors, the coin matcher, the effective-attention and breadth rules, the not-applicable state, the rolling-window request ledger, the spacing rule for rolling sources, the daily close archive, the trial register, the calibration engine, the shadow scoring and readiness report, Mindshare v2, the context metrics, the new payload fields, the new UI states and views, the stream-key setter and its loader.

Existing code in the blast radius with thin coverage: the Hyperliquid narrative adapter (one opt-in integration test never run against the exchange), every provider adapter (mocked failures, no real-contract pin), the Binance archive reader for any coin other than BTC and ETH, and the timing of the frozen record inside the launcher (no test pins that the freeze runs after collection; G-44).

### A3. Required behaviours with no test today

Per-source k; per-source rising threshold; breadth floors; not applicable versus missing; the video group; early set limited to phase 1 to 3 slots; shadow records; readiness counts; the rolling-hour, 5-minute and UTC-day ledgers; matcher precision; the spacing rule; leakage canary; trial register chain; calibration gates; Mindshare fractional, capital-neutral and matched-cohort views; participation breadth; early versus late; prior excess return; terms switches; the ended state; freeze after collection.

---

## Infra Improvement Suggestions

R10 Part B. Required by the research exit gate. Each turns a Hybrid or Agent-Probe area into more automation.

| Id | Area | Suggestion | Effort |
|---|---|---|---|
| I-01 | Provider contracts (H-01) | Record one real, redacted response per provider on the owner PC during the probes (P-01 to P-08, P-11) and replay it offline through `httpx.MockTransport`; add one `-m integration` test per provider for a live check on the PC (the Hyperliquid adapter is the precedent). | medium (small per provider) |
| I-02 | Ledgers | Inject the clock into the rolling-window ledger so "any 60 minutes", "any 5 minutes" and the UTC-day reset are tested deterministically, including a late slot and retries. | small |
| I-03 | Quotas at scale | A synthetic universe of 100 to 300 coins with fake providers that count calls and add recorded latencies; asserts R8.1 counts, limits and the morning-window bound offline (T-09, T-31). | medium |
| I-04 | Narrative seeder | Make `seed_narrative` self-checking like `seed_pairs`: write every designed state (ok, young, low breadth, not applicable, missing, partial, paused budget, switched off, ended) through the real writers and exit with the missing states named, so the e2e cannot run on a silently wrong fixture. all-tests.md recommends exactly this for the narrative seeder. | medium |
| I-05 | Matcher | A labelled homonym corpus kept in the tests only (never in the cache), covering D-30's 23 ambiguous coins and common words; a 10,000-message benchmark behind an opt-in marker for the PC (H-02). | medium |
| I-06 | Calibration | Seeded synthetic worlds: a null world (gates must reject), a planted-signal world (gates must pass), a leakage world (canary must fire). | medium |
| I-07 | Runtime | The launcher already writes per-step logs; add per-step durations to the facts log so the morning-window bound is read from data, not watched (H-03). | small |
| I-08 | Terms | The legal reading stays with the owner (A-02); automate the part that can be: switches default off and a test fails if a source is on without a recorded terms decision. | small |
| I-09 | Chart guard | Derive the chart file list of the web guard from a glob or add a test that every component mounting a chart island is on the list (G-41). | small |
| I-10 | Freeze timing | A launcher shape test that pins the freeze as the last collection step and a refresh test that the record lists the newest date per source (G-44). | small |

---

## R10. Test-scenario discovery by strategy

R10 Part C. Every scenario below is grounded in a harness from A1 or names the new harness from Part B. Coverage requirement noted against each: a behaviour is done only when its Fully-Automated scenario exists; Hybrid and Agent-Probe scenarios stand only where the reason is stated.

### Fully-Automated (T-xx)

| Id | Scenario | Extends | Checks |
|---|---|---|---|
| T-01 | v3-parity-replay | `test_committed_frozen_records_are_byte_identical`, `test_without_new_keys_scoring_is_v1` | With the new code and the v3 config, every committed frozen record re-scores identically; new keys default to today's behaviour (k 0, threshold 10, no breadth floor for old sources). |
| T-02 | effective-attention-golden | `score` and `data_for` style | V-01 to V-07: A_eff, Laplace change with per-source k, C3 computed before the 3-per-author cap, 3 or fewer voices give 0 (measured). |
| T-03 | breadth-floor-boundaries | `world`, `put_change` | 7 versus 8 voices, 2 versus 3, 49 versus 50 DEX transactions: below the floor the change is shown and adds nothing to covered or rising weight. |
| T-04 | not-applicable-is-not-missing | `test_unavailable_source_drops_out_and_is_not_zero`, spot volume "not listed" tests | A coin with no perp market, DEX token, repo or protocol reads not applicable; it is outside covered weight and outside missing counts; a provider outage reads missing. |
| T-05 | voice-zero-rule | `test_zero_needs_canary_and_low_median`, `test_commit_day_cannot_skip_the_zero_rule` | A 0 is stored only when every listed channel or feed was read back past the day start and the canary returned data and the trailing median is under 5; otherwise missing. |
| T-06 | rolling-window-spacing | `test_hyperliquid_forward_single_point` | Rolling 24-hour numbers keep their end time, count only at whole days within the tolerance, are never shifted onto a closed UTC day; no hour-of-day code (guard 13). |
| T-07 | matcher-precision-fixture | new corpus (I-05) | Zero false links on the homonym corpus; watching coins are matched but not scored; message text is not kept after matching. |
| T-08 | request-ledgers | `test_rate_limit_circuit_skips_rest_without_requests`, ledger clock (I-02) | Monid at most 45 in any 60 minutes and 200 per UTC day across Reddit, TikTok and YouTube, empty answers counted; Binance futures data at most 1,000 in any 5 minutes and the used-weight header read; Hyperliquid at most 1,200 weight a minute; GitHub reads `rateLimit`; 418 or 429 stops that source for the UTC day; YouTube never calls `search.list`. |
| T-09 | quota-simulation | I-03 | Calls per provider per day at N = 100, 150, 200 and 300 match R8.1 and stay under every limit; rotated sources visit each coin every 2 or 3 days. |
| T-10 | history-gate-and-evidence | `test_backfilled_flag_excludable`, `test_known_at_time_honours_the_lag_map_for_live_stores` | The live history gate (90 points, or the Q4 rule) holds per source; backfilled points are flagged and excluded; a series without evidence rows is refused by calibration. |
| T-11 | v4-config-validation | `test_invalid_v2_config_is_rejected`, `test_shipped_config_is_v3_with_v1_v2_history` | Rejects unknown sources, overlapping groups, an early source outside the phase 1 to 3 slots, a late source in the early set, bad k, threshold or floor values, unordered history; the shipped-config pin moves to v4 with v1 to v3 history, on purpose. |
| T-12 | shadow-freeze | `test_snapshot_equals_live_result`, `test_changed_config_is_reported_not_written` | Each day writes the live record and each shadow record per window, first write wins, with config hash; a shadow is never served as the live result. |
| T-13 | readiness-report-golden | V-17, V-18 fixtures | Day-one covered weight 27 / 19 / 14 by coin type and 0% of coins able to reach 30; the share grows as sources pass the gate on their dated starts. |
| T-14 | version-per-day-history | `test_history_scores_each_day_with_its_version` | After the switch each chart day is scored with its own version; frozen days before the switch do not change. |
| T-15 | market-slots-golden | `test_exchange_composite_is_sub_weighted_mean_over_present_exchanges` | V-19 (perp +20.00%, Hyperliquid missing +30.00%, the summed reading of +26.67% never appears); DEX transactions summed over mapped pools above the liquidity floor; GitHub 28-day human developers without bots, forks and data repos; the spot slot under Q3b. |
| T-16 | context-facts-inert | `score` | Changing funding, taker ratio, long/short ratio, buy share, DEX share or views leaves score, covered weight, rising weight and the flag unchanged. |
| T-17 | context-metrics-golden | V-09 | Participation breadth (a group counts once), coverage ratio, early versus late log-ratio, prior 7-day excess return with its numeric range; no named buckets. |
| T-18 | mindshare-v2-golden | `test_mindshare_golden_shares_sum_to_one`, `test_mindshare_correct_at_15_narratives` | V-08 fractional 78.57 / 16.67 / 4.76 and capital-neutral 41.47 / 33.63 / 24.90; V-10 matched cohort 0.00% (naive 7.01%); shares sum to 100 within 0.01; fewer than 3 ok coins reads low data. |
| T-19 | price-archive | `test_first_observation_wins` | Closed UTC bars only, first write wins, evidence row, coverage report; a missing close gives a missing label. |
| T-20 | leakage-canary | I-06 | A feature equal to the future label is refused; ranking and winsorising are fitted per training fold; purge H - 1 and embargo of 7 days (V-16). |
| T-21 | trial-register | `test_torn_tail_is_skipped_and_next_append_starts_clean_line`, `test_concurrent_appends_are_whole_lines` | Append-only; the hash chain detects an edited or deleted record; M counts failed trials; never pruned. |
| T-22 | calibration-gates-synthetic | I-06 | Null world: no suggestion; planted world: passes all gates; T_eff under 26: diagnostics only; weights in [0, 0.35] summing to 1; at most 5 points of change per quarter; bootstrap lower bound above 0; PBO under 0.25. |
| T-23 | no-auto-apply | notifier tests with the fake Telegram API | Calibration never writes the live config; the read-out carries the diff table; exactly one Telegram note per report, held in quiet hours. |
| T-24 | sources-panel-states | `test_row_set_is_every_configured_source`, `test_paused_source_shows_reason_code_and_end`, `test_budget_spent_idle_until_next_day_is_not_stale` | One row per configured source, parked ones included, with state, quota used against its limit, coverage and the switch (off by default). |
| T-25 | guards-hold | all guard files | All 16 guards pass with the new files; no frozen allowlist grows; new Reddit modules (if any) get a named narrow HTTP exemption; pin updates (source sets, v4, chart list) happen in the change that needs them; planted negatives still fail. |
| T-26 | secrets-and-privacy | redaction tests, `deny_network` | No key in files, logs or payloads; voice ids stored only as salted hashes under a neutral key; no message text kept; every new test module denies the network; terms switches default off. |
| T-27 | source-ended | `test_pc_off_gap_rescales_not_zero` | After its end date a source reads ended, leaves covered weight (the rest rescales) and frozen days stay as they were. |
| T-28 | payload-additive | `test_payload_is_additive`, `test_router_discovery_new_fields_present`, freshness guards | Existing fields unchanged; new fields additive; every route sits in the router contract with chart health. |
| T-29 | ui-components | DiscoveryTab, DiscoverySourcesPanel, DiscoveryHistoryChart tests | Every new state and column renders the payload's numbers with units; no bucket names; fixtures carry values the UI could not compute itself; new charts carry `<ChartStatus` and are on the guard list. |
| T-30 | e2e-narrative-states | `narrative.spec.ts` "every state", seeder (I-04) | Every new state at 375, 768 and 1280 px through routed bodies, no new horizontal scroll (the two accepted 375 px failures stay the only ones), the sources summary under v4, the Mindshare view and the calibration read-out. |
| T-31 | runtime-budget-simulation | I-03 | A slow source hits its time budget and is reported partial without delaying the others; the simulated pass fits its window. |
| T-32 | freeze-after-collection | I-10 | The day's frozen record is written after the last collection step and lists the newest date per source; a source that arrives later counts the next day. |

### Hybrid (H-xx): automated checks plus one owner-PC step

| Id | Scenario | Why not fully automated | Automated part |
|---|---|---|---|
| H-01 | provider-contract-pins | Provider pages are unreachable from CI and the sandbox | Replay of the recorded responses (I-01) |
| H-02 | matcher-benchmark | Timing depends on the PC | The benchmark itself, behind an opt-in marker |
| H-03 | morning-pass-timing | Real latencies exist only on the PC | Per-step durations in the facts log (I-07) |
| H-04 | first-week-health | Needs 7 real days per source | A summary of quota use, missing days and the breadth-blocked share from files |
| H-05 | key-setup | DPAPI files are made on the PC | Deploy-shape tests of the setter and loader |

### Agent-Probe (A-xx): justified residual

| Id | Scenario | Justification |
|---|---|---|
| A-01 | live-narrative-page | Real provider data cannot reach the sandbox; T-30 covers layout with routed data. An agent opens /narrative over Tailscale at 375, 768 and 1280 px after the first real shadow day and checks states, numbers and wording; screenshots stay outside the repo. |
| A-02 | terms-review-record | Reading provider terms is a legal judgement. The owner records a decision per source; T-26 and I-08 keep every switch off until then. |
| A-03 | calibration-readout-review | The owner reviews the first diagnostics (18-01-27) and the first suggestion table; T-20 to T-23 cover the mechanics. |

**Known-Gap**: none.

---

## R11. Risks

| Id | Sev | Risk | Signal | Mitigation in the SPEC |
|---|---|---|---|---|
| K-01 | H | Telegram changes or blocks the web preview | Parse failures, empty pages | Quarantine and breaker per source; layout canary; the source ends cleanly (T-27) |
| K-02 | H | Monid's free tier changes or ends (no SLA stated) | 4xx answers, changed limits | Clean end state; weights rescale; Monid only for late or mid sources |
| K-03 | M | Neynar Free cannot read channel feeds | Probe P-07 fails | Farcaster stays off; hub fallback only if the owner wants it |
| K-04 | M | DexScreener's tokens limit is lower than 60 a minute | 429s | Design at 60 a minute; ledger; probe P-05 |
| K-05 | H | Homonyms inflate attention (SOL, LINK, NEAR, ONE, PI, M and the rest of D-30's 23 ambiguous coins) | Spikes on common words | Precision corpus (T-07); breadth floors; owner-reviewed aliases |
| K-06 | M | Telegram's floor of 8 channels blocks most coins | Breadth-blocked share | Report the share (H-04); grid tests 5, 8 and 12 |
| K-07 | H | Calibration overfits | DSR, BH, PBO | Trial register counts M; gates 1 to 5; shrinkage; no auto-apply |
| K-08 | H | Look-ahead through backfilled or evidence-less points | Leakage canary | Evidence required; `known_at_time`; T-10, T-20 |
| K-09 | M | Survivorship in labels | Missing-label counts | Point-in-time membership from frozen records; counts reported |
| K-10 | M | The morning pass runs past 08:00 | Step durations | Per-source time budgets; slow sources in the supervisor; T-31, H-03 |
| K-11 | M | Owner workload (15 sources, switches, curated lists) | Switches left off | Research drafts the lists; one decision per source (Q10) |
| K-12 | H | Terms or privacy breach (stored text, author names) | Guards, review | Hashes and counts only; guards 12 and 13; A-02 |
| K-13 | M | Reddit ends in March 2027, near when a new Reddit series would reach 90 points | Dates (V-18) | Q6: skip Reddit or build it knowing it ends |
| K-14 | M | Switching to v4 before new sources mature | Readiness report | Shadow first; owner switch (Q3) |
| K-15 | M | More keys on the PC and possibly in the API process | Deploy-shape tests | Separate per-purpose DPAPI file, step-scoped loading, redaction (Q12) |
| K-16 | L | Trends 429s grow with N | Backoff counts | Rotation beyond about 150 coins (Q7) |
| K-17 | M | Binance IP ban (418) from a futures-data burst | 418 answers | Ledger; stop for the UTC day |
| K-18 | M | Price archive gaps for small caps bias calibration toward large caps | Coverage report | Coverage threshold before a horizon is calibrated; counts shown |
| K-19 | L | A failing test in the blast radius hides a new failure | Baseline per file | Record the baseline first (G-42) |
| K-20 | M | Context facts drift into stance wording on /narrative (D-2, D-33) | Copy review | Numbers only; banned-word guards cover new copy |
| K-21 | M | The PC is off at night: night slots compress after boot and miss the morning freeze | Late arrivals | Spacing rule instead of a fixed capture hour; freeze after collection; late data counts the next day (G-44) |

---

## R12. Owner probes

Each probe runs once on the owner PC, writes nothing to the live cache and keeps no key in logs. Results feed H-01.

| Id | Probe | What it settles |
|---|---|---|
| P-01 | Monid: key on Free; Reddit subreddit posts and TikTok search for 2 queries each; response shape; whether 50 an hour is a clock hour or rolling; the URL path (does it contain `/api/v1/`, which guard 12 flags in Reddit modules?) | BC-03, G-35, Q6 |
| P-02 | Telegram preview: 3 public channels, 2 pages each with `?before=`, 1 request per 2 s; HTML shape; view counts; any block page | BC-30, S-01, K-01 |
| P-03 | YouTube: key; `playlistItems.list` and `videos.list` for 3 channels; units used | BC-08, S-10 |
| P-04 | GitHub: read-only token; one aliased query over 15 repos; `rateLimit` cost | BC-13, S-06 |
| P-05 | DexScreener: `/tokens/v1` with 30 addresses on 2 chains; rate-limit headers | BC-10, G-27 |
| P-06 | Binance OI statistics (1d) and taker ratio for 5 coins other than BTC and ETH; `X-MBX-USED-WEIGHT-1m`; one metrics archive for 3 of them through the zip limits; Hyperliquid universe size in `metaAndAssetCtxs` | BC-11, BC-12, G-30 |
| P-07 | Neynar: free key; one channel feed; credits charged | BC-09, K-03 |
| P-08 | CoinGecko: a Demo key for attention, separate from pair trading; confirm the launcher line that clears the pair-trading key | BC-14 |
| P-09 | Terms reading: Telegram, YouTube API Services, Monid, Neynar, DexScreener, GitHub; one recorded decision per source | A-02, K-12 |
| P-10 | 1d cache coverage: how many scored coins have 400 or more closed daily bars locally | R9.1, G-16 |
| P-11 | News: 15 forums' `/latest.json`, Hacker News search, RSS content types; GDELT stays off | BC-31, S-07 |
| P-12 | Electric Capital taxonomy: how many universe coins map to at least one repo | S-06 |
| P-13 | Timing: one full morning pass with per-step durations | H-03, K-10 |

---

## Open Questions

Research-level questions for the owner. The SPEC carries each one with options and a recommendation (SPEC `## Open Questions`).

| Id | Question | Grounding |
|---|---|---|
| Q1 | Which narratives Mindshare v2 uses (the 11 coin narratives or the 5 keyword ones) | G-17 |
| Q2 | Where Mindshare v2 lives on /narrative | R1.5, R1.9 |
| Q3 | Whether v4 starts as a shadow and the owner switches later | G-02, V-17 |
| Q3b | Whether Hyperliquid volume leaves the spot slot | BC-22, G-09 |
| Q3c | Perp sub-weights for Binance and Hyperliquid | V-19 |
| Q4 | The history gate for live scoring: 90 points for every window, or recent 7 plus window days | G-03, V-18 |
| Q5 | Rising threshold for the new voice sources | G-06 |
| Q6 | Reddit: build it through Monid knowing it ends, or skip it; Arctic Shift stays banned | BC-02, BC-04, G-38, K-13 |
| Q7 | Trends: no batching; rotation only beyond about 150 coins | BC-06 |
| Q8 | Numbers and numeric ranges only, no bucket names | G-19 |
| Q9 | How calibration results reach the owner | BC-28 |
| Q10 | Who drafts the curated lists | K-11 |
| Q11 | Design size of the universe | R8.1 |
| Q12 | Where the stream keys live and where Monid's slots run | G-35, K-15 |
| Q13 | How a weight suggestion becomes a new version | D-22, R1.3 |
| Q14 | Which sources feed Mindshare v2 | F-6, F-7 |
| Q15 | When the daily record is frozen | G-44 |

---

## R13. Web sources (read 08-12-26)

| Id | Source |
|---|---|
| W-01 | YouTube Data API quota costs: https://developers.google.com/youtube/v3/determine_quota_cost |
| W-02 | Neynar rate limits: https://docs.neynar.com/reference/what-are-the-rate-limits-on-neynar-apis |
| W-03 | Neynar pricing: https://neynar.com/pricing |
| W-04 | DexScreener API reference: https://docs.dexscreener.com/api/reference |
| W-05 | Binance USD-M open interest statistics: https://developers.binance.com/docs/derivatives/usds-margined-futures/market-data/rest-api/Open-Interest-Statistics |
| W-06 | Wikimedia Analytics API access policy: https://doc.wikimedia.org/generated-data-platform/aqs/analytics-api/documentation/access-policy.html |
| W-07 | Monid free social API: https://monid.ai/lp/free-social-api |
| W-08 | Monid terms: https://monid.ai/legal/terms |
| W-09 | Hyperliquid rate limits: https://hyperliquid.gitbook.io/hyperliquid-docs/for-developers/api/rate-limits-and-user-limits |
| W-10 | GitHub GraphQL rate limits: https://docs.github.com/en/graphql/overview/rate-limits-and-query-limits-for-the-graphql-api |

The Reddit dates (BC-02) were read in the version 1 session (TechCrunch 30-09-26, Decrypt, PPC Land, TechWyse) and match D-32.

---

## Phase-End Recommendation (RESEARCH)

- **Next step: advance to SPEC** (recommended). The findings are enough for requirements; the open questions are intent questions for the owner, not research gaps. The SPEC is delivered with this file.
- **Strategy for SPEC**: a single sequential agent (done). Parallel or team options would have split one tightly linked requirement set and added cost without new evidence.
- **Optional deep work**: run `vc-validate-findings` over R2 and R4 before PLAN, or run the owner probes P-01 to P-13 first, since six of them can change a design choice (P-01, P-02, P-05, P-06, P-07, P-10).
