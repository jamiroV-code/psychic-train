---
name: research:step-R-data-reliability-layer-spec
description: "Step R SPEC of the quant-platform roadmap: a self-healing data reliability layer before the Step 1 lake. Deterministic healing and class-scoped audit (WAP + invariants), deterministic self-repair (dependency probe, declarative field maps), provenance-safe warm/cold second sources, an orthogonal status model with SQLite SLOs, and a 0 USD LLM repair agent rolled out as read-only diagnostician first, then sandboxed Draft PRs."
keywords: step r, data reliability, self-healing, write-audit-publish, invariants, series class, unit shift, stuck feed, soft 403, sub-source, cross-source, failover, warm backup, cold backup, provenance, slo, mttr, repair agent, diagnostician, context distiller, groq, gemini, draft pr, sandbox, privilege split, incident corpus, rejection memory
date: 19-12-26
revision: r3.6 (24-12-26) b1, b3, b4, b5 and row R1 of (h) follow the corrected R1 PLAN. r3.5 (22-12-26) narrative sign-off on llm_client.py recorded with its conditions. r3.4 (22-12-26) S1 live probe recorded (PC, all six URLs 200); OKX cross-check only; R1 PLAN validated (Gate PASS). r3.3 (22-12-26) owner answers: R1 plan first, Gemini wired but disabled for Step R only, Groq split per Step O r2.2 A6. r3.2 (21-12-26) renamed Step R, phases R1-R5 (owner: no two Step 0s; governance is Step G). r3 (19-12-26), spikes S1 (docs part), S2, S3, S5 run; local model dropped (owner); inline VALIDATE PASS. r2 (19-12-26) owner audit "PASS WITH MAJOR PATCHES" applied (4 CRITICAL, 4 HIGH, 4 upgrades, Q1 to Q4 answered). r1 (19-12-26) first draft from the Gemini Deep Research report.
status: VALIDATED-DRAFT r3.6, D-48 approved 21-12-26 (budget amendment 22-12-26). R1 PLAN written 22-12-26 (`process/features/data-reliability/`), corrected and checked by a fresh session 24-12-26 (D-53, `Gate: PASS`); it waits for PR 360 and the owner's go; R1 comes before Step 1 PLAN (owner 22-12-26). No code. Order (handover section 2): R1, then Step 1 with R2 and R3 beside it, then Step O phase O-1 before R4a (shared Groq ledger built once), R4b and R5 after the laptop move. llm_client.py change: narrative-thread sign-off given 22-12-26 with three conditions: (1) the onboarding bot tests and Cloudflare budget numbers stay unchanged and pass with no assertion edits; (2) the per-model Groq ledger uses budget keys separate from the narrative Monid, YouTube and Neynar keys in `budget_shares.json`; (3) no network call at import time and the Gemini host refused by default, both guarded by a test. PRs 343 and 344 are merged (22-12-26).
---

# Step R: Data reliability layer (self-healing feeds)

## Summary

The site and the quant stack must be able to trust every number. Today the supervisor heals short outages (retry,
backoff, provider breaker) but every persistent fault waits for the owner, partial failures sit in `warning` with no
detail, most datasets have one source, and correctness is checked per payload only. Step R adds these layers:

| Layer | What it does | Runs alone? |
|---|---|---|
| L0 Deterministic healing | Retry, backoff, Retry-After, reconnect, token refresh through existing flows, backfill (exists) plus a level-triggered reconcile pass | Yes |
| L1 Audit and failover | Write-Audit-Publish on every write with checks scoped by series class; switch to a pre-verified second source on its own series; cross-verify key series | Yes |
| L1.5 Deterministic self-repair | Dependency-drift probe (e.g. upgrade `ccxt` in a sandbox and re-test) and declarative field/parameter maps for fragile feeds, before any LLM | Yes, up to a Draft PR |
| L2 LLM repair | R4a: read-only diagnosis + proposed diff to Telegram and the UI. R4b (only after R4a proves itself): sandboxed patch, 6 gates, Draft PR | Yes, up to a Draft PR. Owner merges (Q1 = A) |
| L3 Escalation | Expired key, ToS or geo block, ended free tier, single-ticker corporate action, anything outside the allow-list | Never; one Telegram message |

Hard limit, stated plainly: no system can make a provider that is down for everyone available. Step R guarantees
that (a) a wrong value is never published as right, (b) a verified second source takes over within 30 s where one
exists, with history, and (c) a code-fixable fault has a diagnosis, and later a tested Draft PR, without the owner.

**Cost: 0 USD** (owner rule 19-12-26). Free tiers and local software only; the 5 USD/month research budget (D-46) is
not used here.

**Sources, in conflict order:** (1) `main` at 98b039c; (2) specs on `claude/quant-step1-specs` (Step 1, Step 9, ops
spec r2.2, governance D-38 to D-46); (3) the Gemini report; (4) owner audit of r1 (19-12-26). Claims not checked from
here are `[UNVERIFIED]` and are covered by a spike (section i).

## (a) Facts on main that shape Step R

| # | Fact | Where | Consequence |
|---|---|---|---|
| F1 | The supervisor never disables a dataset on errors. `enabled=False` comes only from code or `system_toggles.json` | `dataset_registry.py`, `freshness_supervisor.py` | "Off" and "broken" become separate states (e) |
| F2 | Automatic pauses: provider breaker (3 failures, 15 min, one half-open probe), budget lock to quota reset, upstream inheritance, collector proxy quarantine | `circuit_breaker.py`, `supervisor_adapters.py`, `route_source.py` | L0 exists; Step R keeps it |
| F3 | Schema-drift and unit-mismatch quarantine never clears by itself | `staging_quarantine.py` | Trigger for L1.5 / L2 |
| F4 | Screener OHLCV already falls back Hyperliquid, then gate, mexc, kucoin, recording the provider | `ccxt_adapter.py:110,698` | Becomes the first user of `sources` (c1); no parallel mechanism |
| F5 | Live on 19-12-26: L2BEAT partial since 13 Dec, `narrative_proxies` partial since 11 Dec, `attention_discovery` never fully green, GDELT parameter refusal fixed by hand (#320) | live summary | Three of four are partial: `status="warning"` with a `partial_*` reason and no per-source detail (`supervisor_adapters.py:113,197,263,292,495,607`). Triggers must be per sub-source (d1) |
| F6 | Step 1 `quality_flag` is a closed set and G1 freezes the six lake columns | Step 1 spec | No new lake flags; verification and failover live in supervisor tables |
| F7 | Step 9 F5 interlock maps supervisor states to `ok / stale / unreachable / quarantined`; Tier 2 after 300 s | Step 9 spec | Step R adds no execution logic; secondary prices are never execution inputs |
| F8 | One provider-host home `llm_client.py`; one allowed extra importer; LLM modules may not use subprocess or git | governance D-41, guards | Proposer and runner are separate (d5); D-48 |
| F9 | Groq free plan, verified 19-12-26 (console.groq.com/docs/rate-limits): 10 RPM, 100 RPD, 8K TPM, 200K TPD per model for `openai/gpt-oss-120b`, `openai/gpt-oss-20b`, `qwen/qwen3.8-27b`; cached tokens do not count, but call #1 is cold | Groq docs | Hard per-call token cap and a distiller (d3) |
| F10 | Narrative code is owned by the narrative thread | owner rule | L2 diagnoses narrative/attention feeds but never patches them in v1 (d6) |
| F11 | Ops spec r2.2 f2: no listener on loopback or any address except api, web and `tailscaled`; f4 preflight fails on unexpected listeners and unregistered users; c4 lists every service user | ops spec | [OPS SYNC] in (g); Step R adds no listener |
| F12 | `llm_client.py` lives at `api/data/attention/llm_client.py` (narrative-owned folder); `PROVIDER_HOSTS = ("api.cloudflare.com", "api.groq.com")`; token estimates use `CHARS_PER_TOKEN_BOUND = 3` | `llm_client.py:42-43` | Adding the Gemini host is a narrative-folder edit: done by or with sign-off from the narrative thread (F10). The distiller (d3) reuses the same 3-chars-per-token bound, so no tokenizer dependency. Sign-off: narrative-thread sign-off given 22-12-26 with three conditions: (1) the onboarding bot tests and Cloudflare budget numbers stay unchanged and pass with no assertion edits; (2) the per-model Groq ledger uses budget keys separate from the narrative Monid, YouTube and Neynar keys in `budget_shares.json`; (3) no network call at import time and the Gemini host refused by default, both guarded by a test. PRs 343 and 344 are merged (22-12-26) |
| F13 | "LSE" here is the **London Strategic Edge** US-equities feed (private, `redistributable=False`), not the London Stock Exchange; `equities_prices.py` already falls back to Hyperliquid equity perps | `lse_adapter.py:1-20`, `equities_prices.py:72,136` | US-only second sources fit; the r2 ".L ticker" concern does not apply |

## (b) L1 Audit: Write-Audit-Publish and class-scoped invariants

### b1. WAP on every write
Every write of provider data passes `api/data/reliability/audit.py::audit_batch(dataset_id, df, ctx) -> AuditVerdict` first. A malformed row is
refused alone and the stored row of that time stays. A batch is refused whole when more than 3 rows and more than 5 % are malformed, when needed
columns are missing, or when it is a challenge page; and, for a series by date or a feed that overwrites its file, when its newest value is malformed.
A pair in a market that never closes counts as failed as soon as rows were refused and its last bar is too old (row "Stuck" of b3), so a feed whose
newest values are all malformed never stays green. What is refused goes to `staging_quarantine` with a closed reason code; the last good value
stays. The caller writes the accepted rows. Step 1's lake writer calls the same function before W2. A guard test holds the list of audited
writes and of exceptions, each with a reason: HTF keeps its own check; `/perp` refuses only what is not a number, R2 adds the rest; Pair Trading joins
in R2; narrative and attention belong to their own thread (F10).

### b2. Series semantic class (new `DatasetSpec` / per-column field)
Each series is one of `price_level`, `stock_macro` (balances, levels like WALCL, TGA, TVL), `flow_volume` (volume, ETF
flows, on-chain flows), `rate_bounded` (funding, yields, percentages), `count_social` (mentions, pageviews, articles).
Every check below names the classes it applies to; an unlisted class is never checked by it.

**Step V's series** (approved 23-12-26): Binance hourly prices `price_level`; volumes, taker volumes and open interest in coins `flow_volume`; the premium index and
the FRED rates and volatility indices `rate_bounded`; `SP500` and `NASDAQ100` `price_level`.

### b3. Checks
| Check | Classes | Rule |
|---|---|---|
| Transport / soft-403 | all | HTTP 200 body with a challenge page (`Just a moment`, `Attention Required`, `Verify you are human`, `cf-chl`) or missing declared anchor keys ⇒ `soft-403` |
| Unclosed bar | bars | Page caches keep the bar that is still forming. Refused is a bar that opens after `now_utc` + 120 s. For the lake (`closed_only`), bars whose close time is after `now_utc` are left out |
| Schema contract | all | Per class: OHLC ordering, price > 0, volume ≥ 0, `event_ts ≤ now + 120 s`, no 0 where the provider sent null; funding bounds from Step 5. The sign is per column: ETF net flows may be negative. A missing volume stays empty and is no fault for crypto bars; for equities the row is refused, because one empty volume makes the stored file unreadable |
| Unit shift 10^k | `price_level`, `stock_macro` only | `\|log10(ratio) − k\| ≤ 0.08`, `k ∈ {±2, ±3, ±6, ±9}`, measured against the **stored** series: the median ratio over the last 24 equal dates, and each new value against the median of the last 24 stored ones. RRPONTSYD (near 0, quarter-end peaks): equal dates only, plus a range of 0 to 10,000 billion. Never on volume, funding or flows |
| Scope of a unit shift | as above | Decided at the end of a run. At least 3 instruments of one provider judged (24 stored rows or more) and all of them shifted ⇒ parser or unit bug, eligible for L1.5/L2. Otherwise likely a split or redenomination ⇒ L3 escalation, never an adapter patch |
| Stuck | bars that trade day and night (crypto, Hyperliquid's equities) | Last bar older than `freshness.is_stale` allows (2 intervals; a stored `1w` bar: 7 days and 900 seconds), or venue A flat while the verified second venue moved > 15 bps over the same window (R2). A state of the sub-source; nothing is quarantined. Zero-volume identical bars alone never trigger. LSE, ECB and series by date have closing days and publication delays and are not judged for it |
| Jump | `price_level` | Closed 1h bars, each judged once: \|log return\| > 8 rolling MADs over 168 h, taken over the hours with a trade (at least 48) and never below 0.1 %: `ok` if a second source confirms within tolerance, quarantined if it disagrees, published with an `unverified-extreme` note if none exists |
| Shrunk history | feeds that send their full history | Fewer than 90 % of the stored rows: recorded, and no row counts as withdrawn (Step 1, W3) |
| Feed-specific | named feeds | ALFRED returns every requested vintage column (max 12 per call; with Step 1). Treasury in millions, NY Fed in dollars (R2); on main WALCL and TGA are in millions, RRPONTSYD in billions |

### b4. Implementation choice
Row-level contracts use **Pandera (MIT)**: one `DataFrameSchema` per frame shape, with a whole-row check that says which rows are refused.
They double as machine-readable schema docs for L2's distiller. The stateful checks (soft-403, unclosed bar, rolling unit shift, stuck, jump) are a small
plain-Python module with no extra dependency. If the spike shows Pandera adds over 50 MB RSS or 2 s import time to
`mysite-api`, replace it with a ≤ 150-line validator (S5).

### b5. Storage
`supervisor.sqlite3`: `audit_results(dataset_id, subsource_id, day_utc, check_id, verdict, hits, first_utc, last_utc, last_run_id)`, one counter row
per day, check and verdict, 90-day retention; and `dataset_subsources` (see "Audit fixes"). No lake column changes (F6).

## (c) L1 Failover and cross-verification

### c1. Registry fields
`DatasetSpec.sources: tuple[SourceSpec, ...]`, primary first; `SourceSpec(source_id, adapter_id, mode, tolerance,
lookback_days, quota_key, verified_utc)`. The Screener chain (F4) is the first user.

### c2. Two backup modes
- **Warm cross-checked** (tier A: BTC, ETH, Hyperliquid majors, FRED liquidity): the secondary is fetched on a light
  schedule (hourly for crypto, daily for macro), its own rolling window stays filled, and every fetch is also the
  cross-check. `verified_utc` renews from these fetches; no separate weekly job.
- **Cold on demand** (everything else): nothing runs while the primary is healthy. On primary failure the secondary
  fetches the last `lookback_days` (14 to 30) in one REST call into its own series, so the chart renders at once.
  Verified at first switch by comparing the overlap with the last good primary bars; a gap over tolerance shows the
  data as `fallback_active` with an "unverified overlap" note.
- Every secondary call is charged to its `quota_key` in the existing budget table. CoinGecko demo shares Pair Trading's
  10K/month: Step R may use at most 10 % of it, and never when Pair Trading's budget is below 30 %.

### c3. Rules
- Each source writes its own series (`<TICKER>@<provider>` today, Step 1 `source_id` later). Never merged, never
  rebased silently. Backtests read one series id and refuse mixed sources.
- The display read returns `active_source_id`, `is_fallback`, `fallback_since_utc`, `switchover_basis_bps`.
- Hyperliquid execution inputs are never replaced (F7). Bybit and OKX only tell "Hyperliquid down" from "our uplink
  down", and serve jump checks.

### c4. Second sources (each limit and reachability re-checked in spike S1)
| Class | Primary | Second source (0 USD) | Mode | Verify rule |
|---|---|---|---|---|
| Hyperliquid perps OHLCV, funding, OI | Hyperliquid `/info` | Bybit V5 (EEA access risk, S1; if blocked: `healthy_single`); OKX V5 for cross-checks only, never shown (OKX API Agreement 9.4 forbids display; owner rejected OKX display 08-12 and 09-12-26 in `sources.json`; OKX OI is approved collect only) | warm | BTC/ETH 1h close vs median ≤ 25 bps (≤ 100 on vol spikes); top-50 alts ≤ 75 bps |
| Spot OHLCV (Screener, Pairs, PT) | Hyperliquid, gate, mexc, kucoin | Kraken (already approved for collect, retain and display as the USD conversion fallback, 10 requests/min budget), Coinbase public | warm for majors, cold for the rest | 3-venue median, drop > 1.5σ or > 50 bps |
| FRED liquidity | FRED/ALFRED | Treasury Fiscal Data (TGA), NY Fed Markets (RRP), Fed DDP (H.4.1) | warm (daily) | same observation date ≤ 0.05 %, declared units |
| Equities (US) | London Strategic Edge adapter (F13), Hyperliquid equity perps already as fallback | Tiingo free (US EOD) | cold | adjusted close ≤ 15 bps |
| DefiLlama stablecoins | DefiLlama | CoinGecko demo (within the c2 quota share) | cold | top-5 stablecoin cap ≤ 2 % |
| On-chain L2 | growthepie, L2BEAT | each other, Blockscout | cold | 7-day % change, not dollars |
| ETF flows | Farside (HTML) | none verified | single | issuer sum = reported total |
| News | GDELT | RSS feeds, Finnhub news | cold | 6 empty windows in a row = broken |
| Social / attention | various | Wikimedia pageviews replaces pytrends | cold | missing stays NULL, never 0 |

Classes with no free second source show `healthy_single`, never verified.

## (d) L1.5 and L2: repair

### d1. Trigger, per sub-source
Adapters report `DatasetRunResult.subsources: list[SubsourceResult(subsource_id, status, error_code, detail_hash)]`
(new optional field; the `partial_*` paths in F5 fill it first). A **sub-source** (an endpoint, provider or source
inside a dataset) enters an episode when all hold:
- it failed ≥ 3 consecutive runs or for ≥ 2 TTLs (min 30 min), whatever the whole dataset's status;
- the error class is code-fixable: `schema_drift`, `malformed_payload`, provider-wide `unit-mismatch`, a parameter
  refusal (4xx other than 401, 403-auth, 429), a declared anchor missing;
- the fingerprint `sha256(dataset_id, subsource_id, exception_type, normalized_schema_diff)` is not suppressed (d7)
  and has no episode in the last 24 h; no Draft PR is open for that adapter.
401, 403-auth, 429, 503, ToS, geo blocks and single-ticker unit shifts go to L3 in Python, before any model call.
L1 failover (c2) for that sub-source starts at the same threshold.

### d2. L1.5 deterministic self-repair (no LLM)
1. **Dependency drift probe:** if the adapter goes through a third-party client (`ccxt`, `telethon`, ...), the runner
   (d5) builds a sandbox with that one package upgraded (`uv lock --upgrade-package <pkg>`) and replays the incident
   fixture plus one live probe. If it passes, the result is a Draft PR that changes only `uv.lock` (and
   `pyproject.toml` if a floor moves).
2. **Declarative field and parameter maps:** fragile feeds (Farside, L2BEAT, growthepie, GDELT first) read their
   selectors, field names and request parameters from `api/data/reliability/adapter_mappings.json` (typed, schema-
   checked). The runner tries known alias candidates from the failing payload's skeleton (same type, similar name);
   a match that passes the gates becomes a 2-line config Draft PR. Aliases carry `added_utc`; an alias unseen for 90
   days is listed for pruning in the next Draft PR.
3. Only if both fail does L2 run.

### d3. Context distiller (deterministic, in the supervisor job of d5)
The model never sees whole files or raw payloads. The job sends: the AST-extracted failing function and its
imports (≤ 1K tokens), a structural skeleton of the failing payload (keys, types, two truncated sample rows, ≤ 400
tokens), the old skeleton from the golden fixture, the traceback tail, the Pandera contract for the frame shape. Hard cap
per Groq call: input + max output < 5,500 tokens, estimated with `llm_client`'s conservative 3 chars per token (F12)
before sending; over the cap ⇒ route to Gemini (d4) or abstain.

### d4. Model routing (all free; Q3 answered 19-12-26; budget split amended 22-12-26, D-48 amendment)
| Role | Model | Step R share per day |
|---|---|---|
| Triage / abstain | Groq `openai/gpt-oss-20b` | 20 calls (Step O fallback 50 on the same model; total ≤ 196K TPD) |
| Diagnosis + patch | Groq `openai/gpt-oss-120b` | 18 calls (Step 8 18, Step 8A 12; total ≤ 195K TPD) |
| Independent review | Groq `qwen/qwen3.8-27b` (preview) | 12 calls (Step O cross-check 25, Step 8/8A overflow 10, shared reserve 8) |
| Large context or Groq exhausted | Gemini API free tier (host `generativelanguage.googleapis.com`) | Step R only. Wired into `llm_client.py` but **disabled** until the owner has read the project's free limits in AI Studio and confirmed the EEA personal-use terms (owner, 22-12-26); then capped at ≤ 50 % of those limits |

**Shared ledger.** One SQLite ledger, Step O's `llm_buckets.sqlite3` (built in O-1, used by `llm_client.py`), enforces every row of every system on the account
(per-model 60 s RPM/TPM and daily RPD/TPD); no system can use another's share, except the outage rule below. Under
shortage the queue order is Step R L2 (P1) before Step O work (P2 to P5). Source: Step O A6
(`step-O-site-operator-spec-r2.3-amendments.md`), approved by the owner 22-12-26.

**Outage day.** Step R's reserved 18 on `gpt-oss-120b` plus the 8-call qwen reserve give 26 Groq calls; beyond that a
P1 episode may borrow from Step O's Cloudflare Workers AI share (≤ 9,000 neurons/day; the distilled bundle fits the
Cloudflare models' context; owner, 22-12-26). Step R otherwise does not use Cloudflare. If all of that is spent, the
episode waits for 00:00 UTC as `repairing (quota)`; L0, L1 and L1.5 keep running. No local model (owner,
19-12-26). SambaNova: not used. `llm_client.py` also reads `x-ratelimit-remaining-*` headers and stops early under
20 % remaining.

### d5. Processes and privilege split (R4b)
| Unit | Holds | Runs | Network |
|---|---|---|---|
| `mysite-operator-llm` (shared with Step O; runs the proposer, `api/data/repair/proposer.py`) | LLM keys via `llm_client.py` only | model calls on the distilled bundle | provider hosts only |
| `mysite-repair-test` (runner, `api/scripts/repair_runner.py`) | no secrets | worktree, gates 1 to 4 | `PrivateNetwork=yes` |
| shadow child (spawned by the runner) | empty environment | gate 6 live fetch of the patched adapter | outbound only to the adapter's registered host(s), via a per-run nftables set or systemd `IPAddressAllow` |
| `mysite-repair-pr` (publisher) | GitHub token (Q2, R4b only) | reads the validated `.patch` + JSON report, pushes `repair/*`, opens a Draft PR via REST | `api.github.com` only |

**Who writes what.** A supervisor job in `mysite-api` finds the episode, runs the distiller (no network, no model) and writes the
request file; the LLM unit, the test unit and the publisher each answer with a result file; the same job reads the results,
moves the episode on, and is the only writer of `repair_episodes`. Folders: ops section (k). On Windows (R4a) the same
files are used between the API and the LLM task.

The publisher never imports or runs adapter code. The proposer never runs code. LLM-patched code never runs where a
secret is.

### d6. Gates (R4b; all must pass, else a Telegram note and no PR)
1. **Allow-list:** only the dataset's declared adapter module (or `adapter_mappings.json`, or `uv.lock`) plus one new
   `api/tests/regressions/test_repair_<id>.py`; ≤ 150 changed lines; no existing test edited or deleted; no
   `subprocess`, `os.system`, `eval`, `exec`, `importlib`, `__import__`, new hosts, raw parquet writes. Never
   `api/data/repair/**`, `api/data/reliability/**` (except the mappings file), `llm_client.py`, `dataset_registry.py`,
   `api/tests/tooling_guards/**`, `api/execution/**`, `process/**`, owner files, narrative or attention modules.
2. **Fail-to-pass:** the regression test on the incident fixture, network denied, fails before and passes after.
3. **Pass-to-pass:** the adapter's tests and all tooling guards pass, network denied.
4. **Backward-compatible golden parity:** stored golden raw fixtures (old shape) still give byte-identical output.
   A patch must accept both old and new shapes (e.g. fallback key lookup); dead aliases are pruned only by the owner.
5. **Independent review:** a different model writes its own fix spec from the bug report, then judges whether the diff
   meets it without hard-coding the fixture.
6. **Shadow run:** shadow child fetches live into a private temp dir (no cache writes) for one window; output passes
   b3 and agrees with the second source within tolerance where one exists.

The R4a change to `llm_client.py` itself is made by the Step R plan under the narrative sign-off conditions (F12); gate 1 still bars any repair PR from touching it.

Up to 2 proposer retries per episode.

### d7. Memory
`repair_episodes(fingerprint, subsource_id, stage, pr_number, outcome, rejection_note, created_utc, closed_utc)` with
`outcome ∈ {merged, rejected_by_owner, abandoned, superseded}`. A fingerprint with `rejected_by_owner` is suppressed
permanently until the error signature changes or the owner sends "retry with note" (UI button or Telegram reply). A
merged fix whose fingerprint returns within 7 days is escalated to L3, not retried.

### d8. Incident replay corpus
Every real incident is saved, redacted, under `api/tests/fixtures/reliability_incidents/<id>/` (payload skeleton,
raw redacted payload, expected verdict, expected fix class). Seeded with GDELT `timespan`, L2BEAT partial,
`narrative_proxies` partial, a GBP/GBX 100x case. CI runs every L1 check over the corpus; R4a accuracy is measured on
it offline (recorded model outputs only, never live calls in tests).

### d9. Rollout
- **R4a Diagnostician** (no GitHub token anywhere, no worktree, no code execution): on an episode, distill, call the
  models, send a structured diagnosis + proposed diff to Telegram and the `/system` page; store it in
  `repair_episodes`. The owner marks each diagnosis right or wrong (one tap).
- **Go/no-go for R4b:** at least 10 real or corpus episodes and ≥ 60 % marked right. Otherwise R4a stays and R4b is
  re-planned.
- **R4b Sandbox + Draft PR:** d5 and d6 as written. Owner merges (Q1 = A). Never auto-merge.

## (e) Status model: two orthogonal fields

**Data state** (exactly one per dataset and per sub-source):
| State | Meaning | F5 mapping (Step 9) | Alerts / SLO |
|---|---|---|---|
| `creator_disabled` | Owner switch or cascade (`turned_off_*`); grey pause icon, never red | `unreachable` | Excluded from SLOs, breaker, repair |
| `dual_verified` | Primary current, confirmed by a second source within tolerance | `ok` | None |
| `healthy_single` | Primary current and audited; no second source exists | `ok` | None |
| `fallback_active` | Primary broken; second source shown as its own series with a badge | `stale` for execution inputs | Telegram once |
| `stale_last_good` | Primary failing, no fallback, last good values shown with their age | `stale`, then `unreachable` past TTL | Telegram for tier A/B |
| `quarantined_broken` | Audit failed, no fallback; new points NULL with a reason code | `quarantined` | Telegram for tier A/B |

**Where it is read (added 23-12-26).** The `status` column of `dataset_state` keeps its present words; nothing that reads it changes. `data_state` is a field of its own,
computed by `reliability.status.data_state()`. From Step 9 on, `supervisor_store.read_health_snapshot()` returns both per dataset, and Step 11's feed passes them on as
they are. Step 9 F5 maps both and takes the worse one. A new data state needs a line there in the same PR.

**Repair overlay** (independent badge): `none | repairing | diagnosis_ready | pr_ready (#N) | repaired_24h`.
`<FreshnessStrip />`, `<ChartStatus />` and `/system` show both. The freshness coverage guards stay unchanged.

## (f) SLOs (SQLite, no SaaS)

`slo_hourly_rollup`, `slo_events` (transitions only), `repair_episodes` in `supervisor.sqlite3`, estimated < 35 MB/year.
Freshness tier A ≥ 99.5 % per 30 days, tier B ≥ 98 %, tier C ≥ 90 % (`creator_disabled` excluded); MTTR L0 < 2 min
median, failover < 30 s, R4a diagnosis < 10 min; cross-verified share ≥ 90 % tier A, ≥ 75 % tier B; silent errors that
reach a page: 0, each one an incident added to the corpus. Daily Telegram digest 08:00 Brussels: budgets, open
diagnoses and PRs, SLO burn.

## (g) Governance and [OPS SYNC]

**D-48 Data reliability layer and 0 USD repair agent (approved by the owner 21-12-26).** Software may quarantine, fail over
to a verified second source on its own series, run L1.5 probes, send diagnoses, and (R4b) open Draft PRs inside the
d6 allow-list. It never merges, never edits owner files, guards, `llm_client.py`, execution or narrative code, never
mixes sources in a series, never replaces execution prices. `llm_client.py` gains the Gemini host only (F12: narrative
thread signs off). `api/data/repair/proposer.py` joins `LLM_CLIENT_IMPORTERS`, the one shared importer list that O-1 creates.
`test_llm_modules_no_subprocess_no_git` extended to `api/data/repair/**`. Must not be weakened: D-2, D-31, D-38, D-41,
D-42, D-46, "no live provider calls from tests".

**[OPS SYNC] ops spec r2.2:**
- Users, units, env files and guard profiles for Steps O and R are one table in the ops spec, section (k). Users here:
  `mysite-repair` (runner, shadow child) and `mysite-repair-pr` (publisher, R4b). The proposer runs inside
  `mysite-operator-llm`; there is no `mysite-repair-propose` unit.
- Units: `PrivateTmp=yes` everywhere (no host `/tmp`), worktrees under the unit's private tmp; research batch slice;
  `ProtectSystem=strict`, the c3 hardening set.
- f2: no new listener (no local model).
- f4: `host_preflight.py` learns the two users.
- e1: the GitHub token gets its own env file readable only by `mysite-repair-pr`, created only at R4b.

## (h) Build order and acceptance

| Phase | Estimate | Delivers | Accept when |
|---|---|---|---|
| R1 Audit + invariants | 11 to 13 h | `audit_batch`, series classes, b3 checks, `audit_results`, sub-source results, `creator_disabled` split, incident corpus seeded | Every check has fixture tests; injected 100x / 1e-3x / 1e6x on a price series quarantined; a 100x volume spike and a −45 % price move not quarantined; a single-ticker shift escalates to L3; weekend zero-volume alts not stuck; owner switches never alert; a tail that ends in a forming bar is written byte-identical to before; one malformed bar is refused alone and its stored value stays; a feed whose newest values are refused does not stay green; a live check on the PC 1 h and 24 h after the merge |
| R2 Second sources | 8 to 12 h | `SourceSpec`, warm/cold modes, quota shares, Bybit/OKX, Treasury/NY Fed/DDP, Kraken/Coinbase | Primary killed in a test: second source on its own series with ≥ 14 days of bars within 30 s; no mixed series; CoinGecko share respected |
| R3 Status + SLOs | 4 to 6 h | Two-field status in UI and API, SLO tables, digest; the status answer names each source with its state, reason and last day (Step Q) | Every dataset and sub-source maps to one data state; F5 mapping test; freshness guards pass |
| R4a Diagnostician + L1.5 | 6 to 10 h | Distiller, routing, budgets, dependency probe, field maps, diagnoses to Telegram/UI, owner right/wrong tap | Corpus replay produces a diagnosis per incident under the token cap; no token anywhere; ≥ 60 % right over ≥ 10 episodes before R4b |
| R4b Sandbox + Draft PR | 20 to 30 h | Proposer/runner/shadow/publisher split, gates, rejection memory, [OPS SYNC] | Drill: renamed JSON field gives a Draft PR with 6/6 gates; a patch that calls `httpx` to a new host fails gate 1 and gate 6; publisher never imports adapter code (static guard) |
| R5 Guards + drills | about 4 h | `test_repair_guards.py`, drills: GBP/GBX 100x, field rename, 6-min Hyperliquid outage with Bybit/OKX up, Groq 429 to `repairing (quota)`; when the owner has switched Gemini on, first to Gemini | All drills pass on the laptop |

Step 1 EXECUTE starts after R1 (its writer needs `audit_batch`); R2 and R3 can run beside Step 1. R4a comes after Step O phase O-1,
beside Step 2; R4b and R5 come after the laptop move (handover section 2).

## (i) Spikes (run 19-12-26 unless marked)
- **S1 Second sources.** Docs part done 19-12-26. **Live part run 22-12-26 11:15:51 to 11:16:14 UTC on the owner's
  Windows PC (Belgian home IP), one run:** all six URLs HTTP 200 with data: Bybit linear BTCUSDT (3 candles), OKX
  BTC-USDT-SWAP (3), Kraken XBTUSD (721), Coinbase Exchange BTC-USD (350), Treasury operating cash balance (1 row), NY Fed
  reverse repo (15 rows). No geo-block, so the `healthy_single` fallback rule is not triggered today. One reading only:
  Bybit's announced EEA limits may still come; the R2 plan keeps the fallback rule and a monthly re-probe. Bybit/OKX
  funding and OI endpoints were not probed: R2 step 0 probes them.
  - Bybit: Belgium is not on bybit.com's restricted list (page updated 16-10-2026), but Bybit's 29-06-2026 EEA notice
    says global-platform access "will be progressively limited" for EEA residents; Bybit EU (MiCA, Austria) is spot
    only, no perps. Public market-data endpoints are not mentioned. **Risk: high** that Bybit perps are cut later.
  - OKX: same EEA pattern assumed until the probe shows otherwise.
  - Rule added: if both Bybit and OKX perps fail the probe (or fail later), Hyperliquid perps become `healthy_single`
    for prices; outage attribution ("Hyperliquid down" vs "uplink down") uses Kraken spot + a DNS/HTTPS check of two
    unrelated hosts instead. Nothing else in the spec changes.
  - Equities: F13 removes the London-listing concern; Tiingo free (US EOD) fits as a cold second source next to the
    existing Hyperliquid equity fallback. Its free-tier terms for personal use are re-read at R2 PLAN.
  - **PC probe (owner runs, about 2 minutes, PowerShell):**
    `foreach ($u in 'https://api.bybit.com/v5/market/kline?category=linear&symbol=BTCUSDT&interval=60&limit=3','https://www.okx.com/api/v5/market/candles?instId=BTC-USDT-SWAP&bar=1H&limit=3','https://api.kraken.com/0/public/OHLC?pair=XBTUSD&interval=60','https://api.exchange.coinbase.com/products/BTC-USD/candles?granularity=3600','https://api.fiscaldata.treasury.gov/services/api/fiscal_service/v1/accounting/dts/operating_cash_balance?page%5Bsize%5D=1&sort=-record_date','https://markets.newyorkfed.org/api/rp/reverserepo/propositions/search.json?startDate=2026-12-01') { try { $r = Invoke-WebRequest $u -UseBasicParsing -TimeoutSec 15; "$($r.StatusCode) $u" } catch { "FAIL $($_.Exception.Message) $u" } }`
    Every line must start with `200`, and the Bybit/OKX bodies must contain candles (not an error code), before R2 PLAN.
- **S2 Unit-shift false positives.** Run on the repo's only real-shaped fixtures (no live data reachable here): 44
  price series (`usd_bars_many.json`), 352 checks, **0 false hits**; injected 100x, 1e-3x, 1e6x all caught; a −45 %
  move not flagged. On three on-chain count series (5,524 checks) the rule fired **3 times** on real early-chain
  growth, which confirms b3's scoping (count and flow classes are never unit-shift checked). The fixtures are small;
  R1 re-measures on the PC's 15m/1h caches and FRED series and must show 0 false hits before the check is enforced
  (until then it logs only).
- **S3 Gemini.** Gemini API Additional Terms (effective 23-03-2026, page updated 28-04-2026): for users in the EEA,
  Switzerland or the UK the Paid Services data terms apply to unpaid quota too, so prompts are not used to improve
  Google products. Human review is not explicitly excluded, so the d3 redaction stays mandatory. Free-tier limits are
  no longer published in the docs ("can be viewed in Google AI Studio"); so Gemini stays off (d4) until the
  owner has read them, and then uses at most half.
- **S4** Dropped: no local model (owner, 19-12-26).
- **S5 Pandera.** `pandera` imported into the api environment: +0.54 s import, +12.5 MB RSS. Under the b4 limits
  (2 s, 50 MB): **keep Pandera.**

## (j) Owner answers (19-12-26)
- **Q1** A: Draft PR, owner merges; never auto-merge LLM-written code.
- **Q2** Hybrid: no GitHub token on the laptop for R4a; for R4b only in the isolated `mysite-repair-pr` unit.
- **Q3** Groq + Gemini free (EEA); no SambaNova. Local model dropped for now (owner, 19-12-26).
- **Q4** Approved: Hyperliquid perps, FRED liquidity, Screener/PT spot first, after the S1 PC probe.

## (k) Non-goals
Trading logic; execution changes beyond reading feed state; paid data or paid LLMs; patching narrative or attention
code (diagnoses only); X scraping replacements.

## (l) Validation (inline, 19-12-26)

Checked: every F-row against main 98b039c (file and line cited); Step 1 G1 columns untouched; Step 9 F5 mapping in (e)
matches Step 9's table (`turned_off_*` ⇒ `unreachable`, `warning` ⇒ `stale`, quarantine ⇒ `quarantined`); ops spec
f2 (no listener added), c4 (two users), e1 (token env file at R4b only); governance guards named in D-48 exist
(`test_llm_modules_no_subprocess_no_git`, provider-host and importer guards); 0 USD per component; no gate can merge.

| # | Severity | Finding | Resolution |
|---|---|---|---|
| V1 | HIGH | `llm_client.py` is in the narrative-owned folder; r2 assumed a free edit | F12; D-48 needs narrative-thread sign-off before R4a |
| V2 | HIGH | Bybit/OKX EEA access may end; r2 had no plan if both fail | S1 rule: `healthy_single` + Kraken/DNS attribution |
| V3 | MEDIUM | r2's ".L ticker" concern was based on a misread of "LSE" | F13, c4 row fixed |
| V4 | MEDIUM | Gemini free limits are not in public docs | d4: off until the owner has read AI Studio, then at most half of those limits |
| V5 | MEDIUM | Both cloud models exhausted had no defined state after the local model was dropped | d4: `repairing (quota)`, retry next quota day |
| V6 | LOW | Unit-shift FP evidence is small-sample | S2: log-only in R1 until 0 false hits on PC caches |

**Gate: PASS** (0 CRITICAL, 0 open HIGH). Preconditions carried forward, not blockers for the spec: S1 PC probe before
R2 PLAN (done 22-12-26); D-48 approved 21-12-26; narrative sign-off on llm_client.py given 22-12-26 with three conditions (F12).

## Review log
- r3.3 (22-12-26) owner answers (items 6, 8, 10 of the Steps 3-4 / Step O decision round): R1 PLAN is written before
  Step 1 PLAN; Gemini is wired into `llm_client.py` for Step R only and stays disabled until the owner checks the AI
  Studio limits and EEA terms; d4 budget split replaced by Step O r2.2 A6 (shared ledger, P1 priority, Cloudflare
  borrow on outage days). D-48 amended accordingly.
- r3.2 (21-12-26) owner: the two "Step 0"s get different names. This step is **Step R (data reliability)**, file
  `step-R-data-reliability-layer-spec.md`; phases 0A, 0B, 0C, 0D-1, 0D-2, 0E are now R1, R2, R3, R4a, R4b, R5. The
  governance set (D-39..D-48) is **Step G**.
- r3.1 (19-12-26) decision renumbered D-47 → D-48: D-47 is already the approved Step 12 portfolio decision
  (governance draft on `claude/quant-step1-specs`). Note: the handover's step table also uses "Step R" for governance
  D-39..D-46; this spec is "Step R (data reliability)" until the owner picks a label.
- r3 (19-12-26) spikes S1 (docs), S2, S3, S5; local model removed everywhere (owner); F12, F13; inline validation V1
  to V6, Gate PASS.
- r2 (19-12-26) owner audit of r1, PASS WITH MAJOR PATCHES. CRITICAL: per-sub-source trigger (d1, F5); Groq 8K TPM
  distiller + Gemini tier (d3, d4); privilege split + [OPS SYNC] (d5, g); invariants scoped by series class, crypto
  stuck by timestamp/cross-venue, single-ticker shifts to L3 (b2, b3). HIGH: backward-compatible golden parity (d6
  gate 4); warm/cold backups, quota shares, Belgian-IP and LSE spikes (c2, c4, S1); orthogonal status fields (e);
  Pandera scope and realistic R4 estimate (b4, h). Upgrades: L1.5 (d2), rejection memory (d7), R4a/R4b rollout (d9),
  incident corpus (d8). Checked against code: F5 partials are `warning` + `partial_*` with no sub-source detail;
  ops spec f2 forbids loopback listeners.

## Audit fixes (22-12-26, checked against main 6e68b9db)

The owner had an agent audit the full set. Where this section and older text differ, this section wins.

| Point | Fix |
|---|---|
| Proposer unit | `mysite-repair-propose` is gone. Step O r2.1 1.3 had already merged it into `mysite-operator-llm`; this spec had not followed. |
| Shared ledger | It is Step O's `llm_buckets.sqlite3`, built in O-1. Phase R4a uses it under the budget key `step_r` and adds only the Gemini host to `llm_client.py`. |
| R4a on the Windows PC | The proposer runs in Step O's LLM task. Its launcher needs a named entry in `test_llm_keys_isolated_to_narrative_bot_only`; O-1 adds it, R4a does not. |
| R1 PLAN | `step-r-r1-audit_PLAN_22-12-26.md`, branch `claude/project-thread-qzpjxr`; a copy is in the project files and in the spec zip. |
| Second audit: sub-source storage (R1) | `dataset_state` has no detail column. R1 stores sub-sources in a new table, `dataset_subsources`. R1 fills `reason` and `last_bar_utc`; the `error_code` and `detail_hash` that d1 needs go into its `detail_json` in R4a, without a schema change. |
| Second audit: sixth partial path | `run_onchain_growth` (`supervisor_adapters.py:607`, `partial_chain_failure`) was missing from F5 and the R1 PLAN. It is the L2BEAT case. |
| Second audit: repair results | d5 now says which process writes `repair_episodes`; the distiller runs in the supervisor job, before the LLM call, not in the test unit. |
| Which field Step 9 reads (found 23-12-26) | Section (e): `status` stays as it is, `data_state` stands beside it, and `read_health_snapshot()` returns both. |
| Step Q (approved 23-12-26): status answer in R3 | The status answer carries name, state, reason and last day of each source, so that a page can say what is late. For six datasets the R1 table `dataset_subsources` holds them; for the others they come from the dataset itself. "Failed, and nothing to show" needs no new word: `unavailable` of today stays. |
| Step V (approved 23-12-26) | Classes for the new series in b2. `lake_xv_binance_hourly`, `direction_option_marks`, `direction_state` and `direction_sources` join the registry and the list of feeds. `direction_state` has a switch of its own: switched off on purpose is not a fault. A missed option capture cannot be fetched again, so it stays a gap and is reported as one. |
| Consistency check (23-12-26) | R4a is no longer named beside Step 1 (it needs O-1). The Groq ledger is Step O's. Gemini starts switched off everywhere in the text, not at 20 requests a day; the R5 drill follows that. |
| Deep check (24-12-26) | b1, b3, b4, b5 and (h) follow the corrected R1 PLAN. Evidence: `briefs/deep-check-corrections_24-12-26.md`. |
