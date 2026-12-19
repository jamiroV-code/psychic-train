---
name: research:step-00-data-reliability-layer-spec
description: "Step 0 SPEC of the quant-platform roadmap: a self-healing data reliability layer before the Step 1 lake. Deterministic healing and audit (WAP + invariants), provenance-safe second sources and cross-verification, an honest status model and SQLite SLOs, and a 0 USD sandboxed LLM repair agent that ends in a Draft PR."
keywords: step 0, data reliability, self-healing, write-audit-publish, pandera, invariants, unit shift, stuck feed, soft 403, cross-source, failover, provenance, slo, mttr, repair agent, groq, ollama, draft pr, sandbox
date: 19-12-26
revision: r1 (19-12-26), first draft from the Gemini Deep Research report "Self-Healing Quant Data Layer" (owner upload 19-12-26), checked against main 98b039c and the quant spec branch claude/quant-step1-specs
status: DRAFT. No PLAN, no code. Needs owner answers Q1 to Q4 and D-47 approval, then VALIDATE.
---

# Step 0: Data reliability layer (self-healing feeds)

## Summary

The site and the quant stack must be able to trust every number. Today the supervisor heals short outages (retry,
backoff, provider breaker) but every persistent fault waits for the owner, most datasets have one source, and
correctness is checked per payload only. Step 0 adds four layers, built in this order:

| Layer | What it does | Runs alone? |
|---|---|---|
| L0 Deterministic healing | Retry, backoff, Retry-After, reconnect, token refresh through existing flows, backfill (exists today) plus a level-triggered reconcile pass | Yes, always |
| L1 Audit and failover | Write-Audit-Publish on every write: invariants, unit-shift, stuck-feed, soft-403 and unclosed-bar checks; switch to a pre-verified second source on its own series; cross-verify key series | Yes, always |
| L2 LLM repair agent | For a persistent code-fixable fault: record a failing fixture, diagnose, patch the adapter plus a regression test, pass 6 mechanical gates, open a Draft PR | Yes up to the Draft PR; merge per Q1 |
| L3 Escalation | Expired key, ToS or geo block, a free tier that ended, anything outside the allow-list | Never; one Telegram message to the owner |

Hard limit, stated plainly: no system can make a provider that is down for everyone available. Step 0 guarantees
that (a) a wrong value is never published as right, (b) a verified second source takes over within 30 s where one
exists, and (c) a code-fixable fault has a tested fix waiting within about 10 minutes, without the owner.

**Cost: 0 USD** (owner rule 19-12-26). Every component in section 8 is free; anything that needs a card or a trial is
rejected. The 5 USD/month research budget (D-46) is not used here.

**Sources, in conflict order:** (1) `main` at 98b039c; (2) `process/research/specs/*` on `claude/quant-step1-specs`
(Step 1, Step 9, governance D-38 to D-46); (3) the Gemini report. Report claims that I could not check from here are
tagged `[UNVERIFIED]` and must be measured in a spike before PLAN.

## (a) Facts on main that shape Step 0

| # | Fact | Where | Consequence |
|---|---|---|---|
| F1 | The supervisor never disables a dataset on errors. `enabled=False` is set only in code or `system_toggles.json` (owner rollout switches) | `dataset_registry.py`, `freshness_supervisor.py` | "Off" and "broken" must become separate states (e) |
| F2 | Automatic pauses: provider breaker (3 failures, 15 min, one half-open probe), budget lock until quota reset, upstream inheritance, collector proxy quarantine | `circuit_breaker.py`, `supervisor_adapters.py`, `route_source.py` | L0 already exists; Step 0 keeps it and adds the reconcile pass |
| F3 | Schema-drift and unit-mismatch quarantine never clears by itself; every later payload is rejected until code changes | `staging_quarantine.py` | Prime trigger for L2 |
| F4 | Screener OHLCV already has a fallback chain: Hyperliquid, then gate, mexc, kucoin, with the supplying provider recorded | `ccxt_adapter.py:110,698` | Reuse; Step 0 generalizes it to a registry field (c1) instead of adding a parallel mechanism |
| F5 | Persistent examples on 19-12-26: L2BEAT partial since 13 Dec, `narrative_proxies` since 11 Dec, `attention_discovery` never fully green, GDELT parameter refusal fixed by hand in #320 | live `/api/freshness/summary` (memory note) | L2 acceptance drills use these shapes |
| F6 | Step 1 `quality_flag` is a closed set (`ok`, `missing`, `provider_flagged`, `seeded_from_cache`, `backfill`, `absent`) and G1 freezes the six columns | Step 1 spec | The report's new flags (`ok_dual_verified`, `fallback_secondary`, ...) are NOT added to the lake. Verification and failover live in supervisor tables (b3, c3) |
| F7 | Step 9 F5 health interlock already maps supervisor states to `ok / stale / unreachable / quarantined` and halts new risk; Tier 2 after 300 s | Step 9 spec | Step 0 adds no execution logic. Secondary CEX prices are never execution inputs |
| F8 | One provider-host home `llm_client.py`; one allowed extra importer (`llm_discovery_client.py`); LLM modules may not use subprocess or git | governance D-41, guards | L2 splits into an LLM-only proposer and an LLM-free runner (d2); needs D-47 |
| F9 | Groq free plan, verified 19-12-26 on console.groq.com/docs/rate-limits: 10 RPM, 100 RPD, 8K TPM, 200K TPD per model for `openai/gpt-oss-120b`, `openai/gpt-oss-20b`, `qwen/qwen3.8-27b`; cached tokens do not count | Groq docs | Budget in (d4) |
| F10 | Narrative code is owned by the narrative thread | owner rule | L2 may not open PRs on `api/data/attention/**` or narrative modules in v1 (d3) |

## (b) L1 Audit: Write-Audit-Publish and invariants

### b1. WAP on every write
Every adapter result passes `api/data/reliability/audit.py::audit_batch(dataset_id, df, ctx) -> AuditVerdict` before
the existing cache write (`cache._atomic_write_json`, `cache.write_ohlcv`, store writers). A failing batch goes to
`staging_quarantine` with a closed reason code and is never written; the last good value stays, the page shows the
state from (e). Later, Step 1's lake writer calls the same `audit_batch` before `append_batch`.

### b2. Checks (deterministic, no network, pandas + Pandera MIT)
1. **Transport:** HTTP 200 bodies that contain a challenge page (`Just a moment`, `Attention Required`, `Verify you are
   human`, `cf-chl`) or miss the adapter's declared anchor keys are `soft-403`.
2. **Unclosed bar:** a bar whose close time is after `now_utc` is dropped for 15m/1h/4h/1d (the weekly carve-out in
   `ccxt_adapter.py:480` stays). Applies to Hyperliquid `candleSnapshot` and Kraken OHLC style payloads.
3. **Pandera schema per dataset class:** OHLC ordering `low <= min(open,close) <= max(open,close) <= high`, price > 0,
   volume >= 0, strictly increasing UTC timestamps, `event_ts <= now + 120 s`, no 0 where the provider sent null.
   Funding bounds from Step 5. `lazy=True` so one pass lists every failure.
4. **Unit shift:** for a positive value `x_t` and the rolling 24-point median `m_t`, quarantine with `unit-mismatch`
   when `min_k |log10(x_t/m_t) - k| <= 0.08` for `k in {±2, ±3, ±6, ±9}`. `[UNVERIFIED: report's 0 false positives on 976
   BTC bars; re-measure on our own archives in the spike]`.
5. **Stuck feed (per calendar profile):** `crypto_24x7` 15m/1h: 4 identical closes with volume 0 is `stuck`;
   `xnys_cash`: only inside sessions; macro: off, staleness only.
6. **Jump:** |1h log return| > 8 rolling MADs is held, not rejected: published `ok` if a second source confirms it within
   tolerance (c2), quarantined if the second source disagrees, published with an `unverified-extreme` note if no second
   source exists.
7. **Feed-specific:** ALFRED `alfredgraph.csv` must return every requested vintage column (max 12 per call);
   TGA (millions) and RRP (dollars) carry declared units.

### b3. Storage
`supervisor.sqlite3` gets one new table `audit_results(dataset_id, run_id, verdict, reasons_json, checked_utc)` with
90-day retention. No lake column changes (F6).

## (c) L1 Failover and cross-verification

### c1. Registry field
`DatasetSpec.sources: tuple[SourceSpec, ...]` ordered primary first; `SourceSpec(source_id, adapter_id, tolerance,
verified_utc)`. A secondary is usable only after a recorded verification run (`verified_utc` not older than 30 days,
renewed by a weekly shadow job). The Screener chain (F4) becomes the first user of the field.

### c2. Rules
- Each source writes its own series (`<TICKER>@<provider>` today, Step 1 `source_id` later). Two sources are never
  merged into one series and never rebased silently.
- The display read picks the healthiest verified source and returns `active_source_id`, `is_fallback`,
  `fallback_since_utc`, `switchover_basis_bps` (last measured gap before the switch).
- Backtests (Steps 5 and 6) read exactly one series id and refuse mixed sources.
- Hyperliquid execution inputs are never replaced (F7). Bybit and OKX are used only to tell "Hyperliquid is down" from
  "our uplink is down", and for jump checks.

### c3. Second sources (from the report; every limit is re-checked in the spike against the provider's own docs)

| Class | Primary today | Second source (0 USD) | Verify rule |
|---|---|---|---|
| Hyperliquid perps OHLCV, funding, OI | Hyperliquid `/info` | Bybit V5, OKX V5 | BTC/ETH 1h close vs median ≤ 25 bps (≤ 100 bps on vol spikes); top-50 alts ≤ 75 bps |
| Spot OHLCV (Screener, Pairs, PT) | Hyperliquid, gate, mexc, kucoin | Kraken, Coinbase public | 3-venue median, drop > 1.5σ or > 50 bps |
| FRED liquidity (WALCL, WDTGAL, RRPONTSYD, DTWEXBGS) | FRED/ALFRED | Treasury Fiscal Data (TGA), NY Fed Markets (RRP), Fed DDP (H.4.1) | same observation date ≤ 0.05 %, units declared |
| Equities | LSE adapter | Tiingo free, Finnhub free `[UNVERIFIED: terms for this use]` | adjusted close ≤ 15 bps |
| DefiLlama stablecoins | DefiLlama | CoinGecko demo | top-5 stablecoin cap ≤ 2 % |
| On-chain L2 | growthepie, L2BEAT | each other, Blockscout | compare 7-day % change, not dollars |
| ETF flows (Farside, HTML) | Farside | none verified | issuer sum = reported total; marked single-source |
| News | GDELT | RSS feeds, Finnhub news | volume floor (6 empty windows in a row = broken) |
| Social / attention | various | Wikimedia pageviews replaces pytrends | missing stays NULL, never 0 |

Classes with no free second source are shown as `healthy_single` (e), never as verified.

## (d) L2 LLM repair agent (0 USD)

### d1. Trigger
A dataset enters a repair episode only when all hold: status `unavailable` or quarantined for at least 2 TTLs (min
30 min); last error class is code-fixable (`schema_drift`, `malformed_payload`, `unit-mismatch`, parameter refusal
4xx other than 401/403/429); the failure fingerprint `sha256(dataset_id, exception_type, normalized_schema_diff)` has no
episode in the last 24 h; no Draft PR is open for that adapter. 401, 403-auth, 429, 503, ToS and geo blocks go to L3
in Python before any LLM call.

### d2. Two processes
- **Proposer** `api/data/repair/proposer.py`: calls only `llm_client.py`; no subprocess, git, file writes or network
  of its own. Input: a redacted bundle (traceback, schema diff, the adapter source, the fixture), `redact_secrets()`
  applied, no keys, tokens, URLs with keys, or local paths. Output: JSON `{root_cause, fix_spec, unified_diff,
  regression_test}`.
- **Runner** `api/scripts/repair_runner.py`: no LLM import. Own systemd unit `mysite-repair-runner.service`,
  `User=mysite-repair`, `ProtectSystem=strict`, in the research batch slice so it never starves the API or exec.
  Creates an ephemeral worktree from a clean `origin/main` under `/tmp/repair-<uuid>` (no `.env`, no data, hooks off),
  runs the gates, deletes the worktree.

### d3. The six gates (all must pass, else the episode ends with a Telegram note and no PR)
1. **Allow-list:** diff touches only `api/data/<x>_adapter.py` (or the dataset's declared adapter module) plus one new
   `api/tests/regressions/test_repair_<id>.py`; ≤ 150 changed lines; no existing test edited or deleted; no
   `subprocess`, `os.system`, `eval`, `exec`, new hosts, raw parquet writes. Never `api/data/repair/**`,
   `llm_client.py`, `dataset_registry.py`, `api/tests/tooling_guards/**`, `api/execution/**`, `process/**`, owner files,
   narrative or attention modules (F10).
2. **Fail-to-pass:** the new regression test, run on the recorded fixture with network denied, fails before the patch
   and passes after.
3. **Pass-to-pass:** the adapter's existing tests and all tooling guards pass, network denied.
4. **Golden parity:** stored golden fixtures for that adapter give byte-identical output, and every b2 check passes.
5. **Independent review:** a second model writes its own fix spec from the bug report first, then judges whether the
   diff meets it without hard-coding the fixture. Different model from the proposer.
6. **Shadow run:** the patched adapter fetches live into a temp dir (no cache writes) for one window and agrees with
   the second source within (c3) tolerance where one exists.

Up to 2 proposer retries per episode. Then 24 h cooldown for that fingerprint.

### d4. Model routing and budget (all free)
| Role | Model | Cap per day |
|---|---|---|
| Triage / abstain | Groq `openai/gpt-oss-20b` | 40 req, 60K tokens |
| Patch + test | Groq `openai/gpt-oss-120b` | 30 req, 80K tokens (Step 8 discovery keeps its 20, narrative its share) |
| Review | Groq `qwen/qwen3.8-27b` (preview) | 30 req, 60K tokens |
| Fallback when Groq is exhausted or down | local `qwen3:30b-a3b` or `gpt-oss:20b` via Ollama on 127.0.0.1, unloaded after each job | unlimited, CPU-bound `[UNVERIFIED: speed and RAM on the laptop; measure with llama-bench]` |

A cached 2.5K-token playbook prefix, about 5K uncached tokens per call, ≥ 40 s between calls. One episode = 3 to 5
calls, so 6 to 10 episodes a day fit. `llm_client.py` reads Groq's `x-ratelimit-remaining-*` headers and stops at
the Step 0 cap or under 20 % remaining, then uses the local model. Gemini free and SambaNova free are optional
extra fallbacks (Q3).

### d5. Output
Branch `repair/<dataset>-<yyyymmdd>-<hash>`, one Draft PR with: root cause, diff, gate results 1 to 6, shadow
comparison, the fixture. Telegram: one line with the link. The page shows `pr_ready` (e). Merge per Q1.

## (e) Honest status model

Seven states, mutually exclusive, computed from supervisor state + `audit_results` + repair episodes; shown by
`<FreshnessStrip />`, `<ChartStatus />` and `/system`:

| State | Meaning | Alerts / SLO |
|---|---|---|
| `creator_disabled` | Owner rollout switch or cascade (`turned_off_*`); grey pause icon, never red | Excluded from SLOs, breaker and repair |
| `dual_verified` | Primary current and confirmed by a second source within tolerance (popover: gap in bps, time) | None |
| `healthy_single` | Primary current and audited; no second source exists | None |
| `fallback_active` | Primary broken; second source shown as its own series with a source badge | Repair may run |
| `repair_in_progress` / `pr_ready` | Repair episode running, or Draft PR waiting (link) | Telegram at `pr_ready` |
| `quarantined_broken` | Audit failed, no fallback; new points NULL with reason code | Telegram for tier A/B |
| `repaired_verified` | Fix merged and first runs green; 24 h badge | None |

## (f) SLOs (SQLite, no SaaS)

Tables `slo_hourly_rollup`, `slo_events` (state transitions only), `repair_episodes` in `supervisor.sqlite3`,
estimated < 35 MB/year. Targets: freshness tier A (Hyperliquid, core crypto) ≥ 99.5 % per 30 days, tier B (macro,
equities, DeFi, on-chain) ≥ 98 %, tier C (news, social, scrapers) ≥ 90 %; MTTR L0 < 2 min median, failover < 30 s, L2
Draft PR < 10 min; cross-verified share ≥ 90 % tier A, ≥ 75 % tier B; silent errors escaped to pages: 0 (every one is
an incident). A daily Telegram digest at 08:00 Brussels lists budgets used and open PRs.

## (g) Governance: draft D-47

**D-47 Data reliability layer and 0 USD repair agent (DRAFT, owner to approve).** Software may quarantine, fail over
to a verified second source on its own series, and open Draft PRs on adapter code inside the d3 allow-list. It may
never merge, never edit owner files, guards, `llm_client.py`, execution or narrative code, never mix sources in a
series, never replace execution prices. Provider hosts added to `llm_client.py`: `127.0.0.1:11434` (local Ollama);
optional Gemini and SambaNova per Q3. Importer guard: allows `api/data/repair/proposer.py` as the second added
importer. `test_llm_modules_no_subprocess_no_git` extended to `api/data/repair/**`. Must not be weakened: D-2, D-31,
D-38, D-41, D-42, D-46, "no live provider calls from tests".

## (h) Build order and acceptance

| Phase | Hours (report estimate) | Delivers | Accept when |
|---|---|---|---|
| 0A WAP + invariants | 6 to 8 | `audit_batch`, b2 checks, `audit_results`, `creator_disabled` split | Each b2 check has a fixture test; injected 100x, 1e-3x, 1e6x shifts quarantined; a real −45 % move not quarantined; owner switches never alert |
| 0B Second sources + verify | 8 to 10 | `SourceSpec`, Bybit/OKX, NY Fed/Treasury/DDP, Kraken/Coinbase adapters; weekly shadow verify | Primary killed in a test: second source shown within 30 s on its own series with badge; no mixed series |
| 0C Status + SLOs | 4 to 6 | Seven states in UI, SLO tables, daily digest | Every dataset maps to exactly one state; freshness coverage guards still pass |
| 0D Repair agent | 10 to 14 | proposer, runner, gates, budgets, Draft PR | Drill: renamed JSON field gives a green Draft PR with 6/6 gates, no network in tests, no secret in the bundle |
| 0E Guards + chaos drills | about 4 | `test_repair_guards.py`, 4 drills: GBP/GBX 100x, field rename, 6 min Hyperliquid outage with Bybit/OKX up, Groq 429 to local model | All drills pass on the laptop |

Step 1 EXECUTE starts after 0A (its writer needs `audit_batch`); 0B to 0E can run beside Step 1.

## (i) Open questions for the owner

- **Q1 Merge policy for agent fixes.** A: Draft PR, owner merges (report's advice: production data shows plausible
  AI patches are often wrong; Meta merged 25.5 % of agent fixes `[UNVERIFIED]`). B: auto-merge only when all 6 gates
  pass AND the diff is ≤ 30 lines in a parser mapping, with automatic revert if the next 3 runs fail audit. Default: A.
- **Q2 GitHub credential on the laptop.** Opening a PR needs a token there, and "no keys on the site host" stands. A:
  a fine-grained token scoped to this repo, contents + pull requests, used only by the runner unit. B: the runner
  writes the patch bundle to a folder and the owner's next session opens the PR. Default: A.
- **Q3 Extra cloud fallbacks.** Groq + local model only (default), or also Gemini free and SambaNova free as hosts.
- **Q4 First feeds for second sources.** Default: Hyperliquid perps, FRED liquidity, Screener spot.

## (j) Non-goals
Trading logic; execution changes beyond reading feed state (Step 9 F5 already does that); paid data or paid LLMs;
fixing narrative or attention code (narrative thread); X scraping replacements (none free exists per the report).
