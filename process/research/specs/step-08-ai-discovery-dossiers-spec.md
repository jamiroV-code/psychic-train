---
name: research:step-08-ai-discovery-dossiers-spec
description: "Step 8 SPEC of the quant-platform roadmap: an owner-triggered, short-lived discovery proposer process that calls Groq through the existing llm_client.py (no new provider-host home), fed only Zone-1 data and a plan-pinned series-metadata snapshot; a strict Hypothesis-to-AST JSON protocol checked against Step 7's DSL, similarity gate and the campaign contract; optional offline PySR as a separate owner CLI (--group discovery, pysr 2.7.x) mapped onto typed Step 7 ASTs; Romano-Wolf stepdown on the Zone-1 and Zone-2 families and prescreen runs in N_eff; immutable hash-chained promotion dossiers built by the worker after Zone 2 and Zone 3 with a read-only sensitivity audit and owner decisions (experiments.sqlite3 schema 4 -> 5); the /research router and page; the D-41 governance sync and the Step 8 hard exit gate."
keywords: step 8, ai discovery, llm_discovery_client, discover_propose, proposer process, network boundary, research worker, d-41, d-38, cloudflare free plan, neurons, groq, tpm, openrouter, dpapi, import-llmkeys, budget, hypothesis to ast, mechanism statement, falsification criteria, candidate_ast, polarity, target legs, campaign contract, series_meta_snapshot, initiator llm_agent, pysr, run_pysr, julia, juliacall, juliapkg offline, --group discovery, symbolic regression, romano-wolf, stepdown, circular block bootstrap, fwer, n_eff, prescreen_runs, promotion dossier, sensitivity audit, dossier decisions, approve_zone3, approved_for_paper, schema v5, /research router, research page, freshness strip, chart status, label scope
date: 09-12-26
revision: r2.1 (10-12-26) — validator r2 PASS; two MEDIUM cleanups (per-draw zero-variance guard, headline-cell sensitivity replays) and D-41 governance sync applied. r2 (09-12-26) — validator r1 review (PASS WITH PATCHES; 4 CRITICAL, 4 HIGH, 2 MEDIUM) applied and owner answers 1–4 recorded; review log at the end. r1 (09-12-26) first draft.
status: VALIDATED-DRAFT (SYNCED to main 40987387, 22-12-26). No PLAN, no code. Depends on D-40 and D-41 (approved 21-12-26) and Steps 1 (r5), 2 (r3), 5 (r3), 6 (r2.2), 7 (r2.1).
---

# Step 8: AI discovery, multiple-testing accounting, promotion dossiers and `/research`

**STATUS: VALIDATED-DRAFT (SYNCED to main 40987387, 22-12-26).** No PLAN, no code. Narrative and Pair Trading facts are
synced to main 40987387 (22-12-26); `[STEP-n SYNC]` tags against that step's merged code;
`[PLAN VERIFY]` items are checked during PLAN.

## Summary

Step 8 lets a model **propose** and the owner **decide**, while nothing that talks to a network can read lake data.

(a) **Proposer.** A short-lived owner CLI is the only place where discovery LLM calls happen. It sends to Groq
through the existing `llm_client.py`, which stays the single provider-host home. It sees only Zone-1 prescreen
results, Zone-1 trial statistics, prior `ast_canonical` strings and a series-metadata snapshot pinned on the zone
plan. Each answer is turned into a strictly validated proposal (mechanism, falsification criteria, AST, polarity,
legs). A proposal must pass Step 7's DSL and similarity gates and match its campaign before it is enqueued as a
`zone1` job. The research worker stays network-free, and discovery never spends narrative onboarding's Cloudflare
neurons.

(b) **PySR.** It is optional and offline (`--group discovery`). It runs as its own owner CLI process on Zone 1 only,
never inside the worker. Its Pareto front is converted into typed Step 7 ASTs, which go through the same gates and
ledger.

(c) **Multiple testing and dossiers.** Romano–Wolf stepdown p-values are computed on the Zone-1 and Zone-2 families,
and prescreen runs count in `N_eff`. The worker builds an immutable promotion dossier for every Zone-2 candidate,
with a read-only sensitivity audit and a hash-chained owner decision trail (schema 4 → 5).

(d) **`/research`.** A router and page show zone plans, prescreen leaders, proposals, the ledger audit and the
dossiers, and record owner decisions. Zone 3 stays CLI + TTY.

Nothing here changes a monitoring page, `direction/history.sqlite3` or any execution rule set.

## Source hierarchy and conflicts resolved

Order: (1) `main` @ `916f1a58`; (2) `process/context/{decisions,north-star,architecture}.md`,
`api/tests/tooling_guards/`, `web/lib/__tests__/freshness-coverage-guard.test.ts`; (3) `governance-d39-d42-draft.md`
(D-40, D-41), Step 1 r5, Step 2 r3, Step 5 r3, Step 6 r2.2 (`claude/quant-step6-validation-spec` @ `1776745e`), Step 7
r2.1 (`962d3079`); (4) roadmap §5.2, §5.3, §5.4, §8.3 only.

| # | Lower source says | Higher source says | Spec follows |
|---|---|---|---|
| C1 | D-41's first draft and the brief: `llm_discovery_client.py` is the one named addition to `test_provider_hosts_only_in_llm_client` ("two provider-host homes"). | `main`: `llm_client.py` is "the only module that talks to LLM providers (D-PLAN-7; provider-host invariant)" and `LlmClient` already takes an injected `Budget` (`llm_client.py:1, 257-268`). | `llm_discovery_client.py` sends **through** `llm_client.LlmClient` with its own settings and budget. Provider hosts stay in `llm_client.py` only, so the host guard is **unchanged**. The one named D-41 addition is an importer allowance: `llm_discovery_client.py` is the only new module allowed to import `api.data.attention.llm_client` ((a), S8-G2). Owner answer 1. |
| C2 | D-41's first draft: discovery shares D-38's Cloudflare free plan with "a separate daily sub-budget". | `main`: `FREE_NEURONS_PER_DAY = 10_000` per account (`llm_onboarding_settings.py:25`); narrative `daily_neuron_cap = 9000`; `Budget.refusal` refuses when `spent + reserve > cap`, with `reserve = 1,600` while a model has no measured history (`llm_client.py:148-162`). | Cloudflare headroom is at most 500 neurons/day, below the 1,600 default reserve, so a discovery Cloudflare call would always be refused. Iterative search does **not** fit the free plan. Discovery uses **Groq free** (already in `PROVIDER_HOSTS`, disabled for narrative); Cloudflare providers are refused in discovery settings. Owner answer 2 (D-41 amendment). |
| C3 | Roadmap §5.3: ledger at `<root>/experiments/trials.sqlite3`. | Step 6 r2.2: `experiments.sqlite3`, `experiments_queue.py` sole opener. | Step 6. |
| C4 | Roadmap §5.4: human transitions in `<root>/research/promotions.jsonl`, replicating `confirmation_log.py`. | Brief: dossiers under `<root>/research/dossiers/` and `experiments.sqlite3` 4 → 5 via `experiments_queue.py`. | Brief. The chain semantics are Step 6's (per-table `prev_digest`/`digest`, triggers, `verify()`); the dossier body is a write-once file whose SHA-256 is chained ((c)). |
| C5 | Roadmap §5.2: PySR over "nonlinear combinations of 3–6 pre-screened features". | Step 7: DSL has 9 operators, no `+ − ×`; `ratio` and `clip` give a `generic` type, and a `generic` root cannot be traded (`untyped-signal-root`); values off the grids are never snapped silently. | PySR operators are only `ratio` and `clip`, over inputs of ≤ 2 nodes, and every `generic` root is wrapped in `rob_z(·, 90)`. Off-grid constants are rejected, or re-proposed as a **separate**, flagged rounded candidate ((b)). |
| C6 | r1 cited a stale mirror (`1.5.9`); roadmap §8.3: "v2.7.2 Oct 2026". | Validator r1 and r2: PyPI stable `pysr 2.7.3` (23-11-26), Apache-2.0, pure-Python `pysr-2.7.3-py3-none-any.whl` (confirmed on official PyPI by the validator). | Pin `pysr==2.7.3` (or the newest 2.7.x at PLAN); no alpha. `[PLAN VERIFY: PyPI page, requires_dist, juliacall pin, SymbolicRegression.jl depot layout for offline precompile]` |
| C7 | D-40's first draft: `test_perp_label_scope.py` gains a `/research` allowance. | Brief and Step 6 precedent: zero allowance if avoidable. | No allowance. Page code uses positive / negative, long / short; model-written text is runtime data, not source ((d)). |
| C8 | Step 7 r2.1: `N_eff_z1 = K_onc + n_unknown + n_excluded`; prescreen accounting deferred to Step 8. | Brief: specify how prescreen runs count. | `N_eff_z1` adds `n_prescreen_runs` (each run is one unseen look); prescreen runs are not in Romano–Wolf families (no return series) ((c)). `[STEP-7 SYNC]` |
| C9 | Step 7: `zone3_unlock` requires a completed `zone2` trial. | Roadmap §5.4: "Approve to Zone-3 Holdout" is a human state transition on the dossier. | `zone3_unlock` additionally requires an `approve_zone3` dossier decision for the candidate. `[STEP-7 SYNC]` |
| C10 | Step 7: only `research_worker.py` calls `zone_gateway.open_for_job`; zone plans store boundaries and `ingest_cutoff` only. | Step 8 needs PySR outside the worker and series metadata without a lake import. | `api/scripts/run_pysr.py` becomes the second allowed caller, for its own `pysr_search` job row only. `zone_plans` gains `series_meta_snapshot_json` + `series_meta_sha256`, written by `zone_plan.py create` (registry metadata only, no observations). `ZoneGateway.narrow('zone1')` returns a Zone-1-bounded view of a later-zone gateway (narrowing only). `[STEP-7 SYNC]` |

## Facts on `main` and in validated specs that shape Step 8

| # | Fact | Consequence |
|---|---|---|
| F1 | `llm_client.py`: `httpx`, redirects off; `PROVIDER_HOSTS = ("api.cloudflare.com", "api.groq.com")` (`:42`); strict local JSON-schema parse, one retry on schema failure only; fallback to the next provider on 5xx, timeout, network error, 4xx, a non-Cloudflare 429, empty or truncated answers; a Cloudflare 429/4006 stops all calls for the UTC day; errors carry fixed codes only; `redact()` strips key values. `LlmClient(settings, transport, clock, sleep, env, budget)` (`:257`). | Reused as is; discovery passes its own `Settings`, `Budget(path=…)` and, in tests, an `httpx.MockTransport`. |
| F2 | `llm_client.Budget` (`:118-195`): before **every** send, including the schema retry, `refusal()` checks `calls ≥ daily_call_budget`, `per_item[item_key] ≥ per_coin_call_cap`, and `neurons + reserve(model) > daily_neuron_cap`; `reserve(model)` is the largest measured `cf-ai-neurons` cost of the last 14 calls, else `DEFAULT_RESERVE = 1,600`; only Cloudflare responses carry the header, so a Groq model never gets history. `_pace()` (`:386-390`) sleeps until `min_seconds_between_calls` has passed since the last send, also before the retry. `neurons()` uses the provider's rates (Groq: 0 ⇒ cost 0). | For a Groq-only discovery config, `daily_neuron_cap` must be ≥ 1,600 or every call is refused (`neuron-cap`); it is set to 9,999 and spends nothing. Pacing also spaces the retry. |
| F3 | `llm_onboarding_settings.py`: `daily_call_budget ∈ [0, 100]`, `per_coin_call_cap ∈ [1, 5]`, `daily_neuron_cap ∈ [0, 9,999]`; `api/data/llm_onboarding.json`: mode `live`, `cloudflare-qwen`, `cloudflare-gpt-oss`, and `groq` (`openai/gpt-oss-120b`, **disabled**); `daily_neuron_cap` 9,000. | Groq needs no new host and no narrative change. |
| F4 | `deploy/_common.ps1:990-1026` `Import-LlmKeys`: decrypts the DPAPI blob `llm_keys.dat` into `CLOUDFLARE_ACCOUNT_ID`, `CLOUDFLARE_AI_TOKEN` and `GROQ_API_KEY` for the calling process only; called only by `start-narrative-bot.ps1` (`set-llm-keys.ps1` stores the blob). | The proposer needs a launcher that imports `GROQ_API_KEY` only ((a)). |
| F5 | `test_freshness_coverage_guards.py`: `find_provider_host_leaks` (hosts only in `LLM_CLIENT`, `openrouter.ai` nowhere incl. `api/data/*.json`), `find_llm_subprocess_or_git` (globs `api/data/attention/llm_*.py`), `find_llm_tests_without_deny_network` (globs `api/tests/data/attention/test_llm_*.py`), overlay-location test, `PAGE_ROUTER_CONTRACTS`, `find_raw_atomic_write_violations`, `SQLITE_CONNECT_ALLOWLIST`. `api/tests/network_guard.py:11` `deny_network(monkeypatch)`. Today's importers of `llm_client`: `llm_onboarding_bot.py`, `llm_onboarding_validate.py`. | Extended globs (S8-G2); host list and `LLM_CLIENT` unchanged. |
| F6 | `test_approval_store_guard.py`: no `*.approval.json` tracked; `.gitignore` has `*.approval.json` and `**/approvals/`. `api/data/cache.py:232` `_atomic_write_bytes` (temp, fsync, `os.replace`, temp removed on error). | Dossier files: never tracked, written atomically through the cache helper. |
| F7 | `test_perp_label_scope.py`: `LABEL_PATTERN` (`aggressive`, `delta neutral`/`delta-neutral`, `passive`, `bullish`, `bearish`) in `web/app/`, `web/components/`, `web/lib/`, `web/islands/`, `api/routers/`, `api/models/`, `api/analytics/`, `api/data/`. | `/research` source avoids those words (C7). |
| F8 | `freshness-coverage-guard.test.ts`: every `web/app/**/page.tsx` mounts `<FreshnessStrip`; every listed or discovered `*Chart.tsx` mounts `<ChartStatus`. | (d) page and charts. |
| F9 | `api/pyproject.toml`: `requires-python >= 3.12`; groups `dev`, `xreader` (never installed by default or in CI); CI runs `uv sync --project api`; PC syncs use `uv sync --project api --frozen --group xreader`. | `discovery` follows the `xreader` precedent; deferred install (owner answer 3). |
| F10 | Step 1: `jobs(…, result_json, error_code)`; `series_registry(…, display_name, …)`. Step 6: the worker writes `jobs.result_json` after the trial row. Step 7: `prescreen_runs` stores run metadata and `result_sha256`; the leaders and scores are the job's `result_json`. | `Zone1LedgerView` joins on `job_id` and checks the hash ((a)). |
| F11 | Step 7 r2.1: `ZoneGateway` and `_ZONE_TOKEN`; zone jobs; `candidate_hash`; Zone-2 contract (`n_eff_source = 'zone1_plan'`); DSL types (`ratio`, `kalman_resid`, `if_regime` ⇒ `generic`; `clip` keeps its input type; `generic` roots refused), caps, leaf-grounded similarity (params ignored, `> 0.70` rejected, no override), `dsl_rejections`; `prescreen_runs`; check 1 "Step 8 adds exactly one". | Step 8 builds on these; changes are the `[STEP-7 SYNC]` items C8–C10. |
| F12 | Groq free plan (checked 19-12-26, replaces the 09-12-26 figures): `openai/gpt-oss-120b` 10 RPM, 100 RPD, 8K TPM, 200K TPD, per account. | Per-call and daily caps sit below them `[PLAN VERIFY: the account's own limits page]`. |

---

## (a) LLM discovery client and process boundary — `api/data/research/llm_discovery_client.py`

### Which process may do what

| Process | Network | Lake | Zone 2/3 data or metrics | Writes |
|---|---|---|---|---|
| **Proposer** (`deploy/run-discover-propose.ps1` → `python -m api.scripts.discover_propose`, owner-started, short-lived) | Groq only, via `llm_discovery_client` → `llm_client.LlmClient` | **Never** (imports no `catalog_store`, `zone_gateway`, `duckdb`, `api.analytics.backtest.data`) | Never (`Zone1LedgerView` only) | `proposals`, `dsl_rejections`, `zone1` `dsl_eval` jobs via `experiments_queue` |
| **PySR runner** (`python -m api.scripts.run_pysr`, owner-started, short-lived, optional) | **Never** (no network import; Julia offline, (b)) | Zone 1 via its own `pysr_search` job's gateway | Never | `pysr_runs`, `dsl_rejections`, `zone1` `dsl_eval` jobs |
| `mysite-research-worker` | **Never** (Step 7 check 1; never imports `llm_client`, `httpx`, `juliacall`, `pysr`) | Yes, via `ZoneGateway` | Per zone job (Step 7) | Trials, reports, `romano_wolf_reports`, dossier files and rows |
| `mysite-api` (`/research` router) | Never | Never | Owner view only | `dossier_decisions` only |

- Neither CLI is a service. `mysite-api`, the FreshnessSupervisor, `research_worker.py`, PC scheduled tasks and
  GitHub workflows never start them (AST/text guard, S8-G1). They exit when done.
- **Keys:** `deploy/run-discover-propose.ps1` dot-sources `_common.ps1`, calls `Import-LlmKeys -Names
  @('groq_api_key')`, then runs the proposer in that process. `-Names` is a new optional parameter; without it the
  function behaves exactly as today, so narrative is unchanged. Only `GROQ_API_KEY` reaches the proposer;
  Cloudflare values are not loaded. Comments that say "narrative bot only" are updated to name the launcher.
- **`Zone1LedgerView`** (in `api/data/trial_ledger.py`, `[STEP-6/7 SYNC]`), read-only through `experiments_queue`.
  It never selects from `validation_reports`, `romano_wolf_reports`, `zone3_*`, `dossiers` or non-`zone1` trial
  statistics (SQL-text guard plus planted canaries, S8-G3). Readers:
  - `zone1_trials(plan_id)`: ids, `ast_canonical`, `candidate_hash`, status, raw single-trial statistics;
  - `all_ast_canonical(plan_id)`: every zone, strings only;
  - `prescreen_results(plan_id)`: joins `prescreen_runs` to `jobs.result_json` on `job_id` and returns a run only if
    `sha256(result_json UTF-8 bytes) == result_sha256`. A mismatch skips the run and logs `ledger-integrity`;
  - `series_meta(plan_id)`: the plan's `series_meta_snapshot_json`, verified against `series_meta_sha256` (C10);
  - `zone_plan(plan_id)`: boundaries only;
  - `campaign(campaign_id)`: the Step 6 contract fields.

### Provider and budget contract (settles D-41's `[ROADMAP CHECK §5.2–5.3, §8.3]`)

- **Settings:** a new owner file `api/data/llm_discovery.json`, never written by software (D-31), validated by
  `llm_discovery_client.load_settings()` into `llm_onboarding_settings.Settings` plus discovery fields:
  - `mode ∈ {off, live}`, default `off`; a bad file ⇒ `off` plus a fixed-code error;
  - `providers`: kind `openai` with host `api.groq.com` only. A `cloudflare` provider is refused
    (`cloudflare-headroom`, C2), and `openrouter.ai` anywhere fails validation (the existing guard also scans
    `api/data/*.json`);
  - `daily_call_budget`: default 18, ≤ 18 on `openai/gpt-oss-120b` (D-48 amendment, owner 22-12-26); overflow on
    `qwen/qwen3.8-27b` at most 10 a day, shared with Step 8A;
  - `per_coin_call_cap`: calls per proposer run, default 3;
  - `min_seconds_between_calls`: default 60, ≥ 60;
  - `prompt_char_cap`: default **9,000**;
  - `max_completion_tokens`: default **2,500**, sent with `reasoning_effort: "low"` and `include_reasoning: false`
    (this model always reasons, inside the completion limit); an answer is parsed only on `finish_reason == "stop"`;
  - `proposals_per_call`: ≤ 2;
  - `daily_neuron_cap` is fixed internally at 9,999. Groq costs 0 neurons, and a lower cap would always be refused
    because of the 1,600 default reserve (F2).
- **Per-call and per-minute bound.** The client's prompt bound is 3 chars/token, so 9,000 chars ≈ 3,000 tokens. Plus
  `max_completion_tokens` 2,500, a call is at most about 5.5K tokens, under 8K TPM. Two such calls in one minute would
  not fit, so `_pace()` spaces every send, the schema retry included, by ≥ 60 s, and the shared per-model minute bucket
  in `llm_client.py` (Step O A6) refuses a send that would cross 8K. Daily: 18 calls and a token share of 63K on
  gpt-oss-120b, whichever is reached first (Step O 2.2: Step R 90K, Step 8 63K, Step 8A 42K, total ≤ 195K of 200K).
  `[PLAN VERIFY: gpt-oss-120b on Groq returns a complete answer of 2 proposals within 2,500 completion tokens; a
  truncated answer is `truncated`, still counted as a call; fallback: 1 proposal per call]`
- **Shared Groq account.** One ledger in `llm_client.py` enforces every system's share. Narrative onboarding and Step O
  never use `openai/gpt-oss-120b`; the validator refuses a `daily_call_budget` above 18. This replaces the older
  "discovery + narrative ≤ 40" rule. Step O phase O-1 builds the ledger (build order row 3, before this step).
- **Budget state:** `Budget(path=<SCREENER_DATA_ROOT>/research/state/discovery_budget.json)`, outside the checkout
  (overlay-location test extended). Narrative's `budget.json` is never opened. `item_key` = the proposer run id, so
  `per_coin_call_cap` bounds the calls of one run.

### Hypothesis-to-AST protocol

`discover_propose --plan P --campaign C [--calls N]`, where `C` must be a `zone1` campaign of `P`.

1. **Context (Zone 1 only, deterministic, ≤ `prompt_char_cap`).** Built from `Zone1LedgerView`; truncation order is
   fixed and logged, and the context's `sha256` is stored. Zone-2/3 rows, reports, DSR, PBO, RW p-values and dossier
   content never enter it. Contents:
   - the DSL grammar card (operators, types, windows, constants, caps, threshold table, `LEAF_CALENDARS` classes);
   - the campaign contract (instrument or legs, kind, hedge, cadence; the period is omitted);
   - up to 30 prescreen leaders (id or `ast_canonical`, horizon, `|IC|`, ICIR, dCor, MI ranks, cluster);
   - up to 30 most recent `zone1` trials with raw Zone-1 statistics;
   - up to 60 most recent `ast_canonical` strings.
2. **Answer schema** (strict, `additionalProperties: false`, parsed by `llm_client.parse_answer`; the mechanism comes
   first):

   ```
   {"proposals": [                                         // 1 to proposals_per_call items
     {"mechanism_statement":    str (≤ 1,200),
      "counterparty":           str (≤ 400),
      "falsification_criteria": str (≤ 600),
      "candidate_ast":          object,
      "polarity":               "mean_revert" | "momentum",
      "target_legs":            [{"instrument": str, "weight": number}],   // 1 to 4 legs
      "hedge":                  "none" | "btc_beta"}
   ]}
   ```
3. **Mechanical checks, in order** (no lake read; metadata from `series_meta(P)`). A failure appends one
   `dsl_rejections` row with `initiator = 'llm_agent'` and its code, and the proposal stops:
   - every leaf is in the plan's snapshot (`series-not-in-plan`);
   - Step 7 `dsl.parse` with that metadata (grammar, caps, grids, types, calendars, root type, thresholds);
   - mechanism consistency: the statement names every leaf by `series_id` or snapshot `display_name`
     (`mechanism-inconsistent`);
   - legs: `Σ|w| = 1` within 1e-9 and `normalize_instrument` succeeds (Step 5 codes);
   - campaign match: kind, instrument or leg set, and hedge equal the campaign's contract (`campaign-mismatch`,
     checked here so no job fails later) `[STEP-6 SYNC: encoding of a basket campaign's leg set]`;
   - Step 7 similarity `> 0.70` against every trial of the plan **and** earlier accepted proposals of the same run
     (`ast-too-similar`).
4. **Accept.** Append a `proposals` row before any job: `proposal_id`, `plan_id`, `campaign_id`, `initiator`,
   provider, model, `context_sha256`, `response_sha256`, the texts, `ast_canonical`, `ast_hash`, `candidate_hash`,
   `polarity`, `legs_json` and `created_utc`, hash-chained (v5). Then enqueue one `zone1` `dsl_eval` job in campaign
   `C` with `jobs.initiator = 'llm_agent'` and `jobs.proposal_id`. The worker copies `initiator` from the job row into
   `trials.initiator`, never from parameters.
5. **No code path:** model text is stored and shown as data, never parsed as code, a path, a URL or a command.

---

## (b) Optional offline symbolic regression — PySR as its own owner CLI

- **Packaging.** `api/pyproject.toml` gains `[dependency-groups] discovery = ["pysr==2.7.3", "juliacall==<pin>"]`.
  Pins are exact and hash-locked in the universal `uv.lock`; shared packages keep the main lock's versions, as
  `xreader` does `[PLAN VERIFY: requires_dist incl. scikit-learn/sympy/pandas/click, Windows + Linux py3.12 wheels, no
  sdist builds]`. It is not a default group. CI's `uv sync --project api`, `mysite-api` and `mysite-research-worker`
  never install or import it. scikit-learn is already present through `purgedcv` (Step 6, worker only); PySR's group adds the rest, and Step 7's "no sklearn" rule for
  `prescreen.py` stays. Owner answer 3: the pins, code and pure-Python tests ship now; installing on the PC (and
  adding `--group discovery` to `sync-main.ps1`) waits until the LLM loop has real Zone-2 candidates.
- **Offline Julia.** `juliacall` downloads Julia and `SymbolicRegression.jl` at first import unless they are already
  provisioned. Provisioning is a separate owner step, `python -m api.scripts.discovery_setup`, run with network by the
  owner. It resolves and precompiles the Julia project into `<SCREENER_DATA_ROOT>/research/julia/` and writes a
  manifest with hashes `[PLAN VERIFY: PySR 2.7.x depot/precompile layout]`. `run_pysr` refuses to start
  (`julia-not-provisioned`, before importing `juliacall`) unless the manifest verifies and `PYTHON_JULIAPKG_OFFLINE=yes`
  and `JULIA_PKG_OFFLINE=true` are set. An OS firewall rule for the PySR runner is an optional owner hardening step.
- **Process (C10).** `python -m api.scripts.run_pysr --plan P --campaign C --horizon h --inputs <ids> [--seed s]
  [--round-to-grid]`:
  1. appends its own `pysr_search` job row (`zone1`, claimed by itself);
  2. opens a Zone-1 gateway through `open_for_job` (second allowed caller, own job only) and builds the panel with
     Step 7's `panel_dag`;
  3. fits PySR with `deterministic=True`, `parallelism="serial"`, a fixed `random_state` and Julia threads ≤ 4;
  4. writes `pysr_runs` before any enqueue, enqueues the accepted candidates, and exits.

  Julia's memory and any Julia socket exist only in this short-lived process. The worker's service lifecycle is
  untouched, and no Task Scheduler restart is involved.
- **Typed search space.** Inputs are 3–6 columns, each a DSL sub-expression of **≤ 2 nodes** with a typed output
  (`rob_z(leaf, w)` or `pct_rank(leaf, w)`, `w` from prescreen leaders). The target is the standardised Zone-1 forward
  log return `R_h` from `outcome_frame`. Operators:
  - binary `ratio` (fixed Julia definition: NaN when `|y| ≤ 1e-12`, Step 7's null rule);
  - unary `clip1`, `clip2`, `clip3`;
  - no `+ − × exp log`, and the constants feature is disabled.

  These Julia operator definitions are module constants, never input.
- **Root typing and identity.**
  - Root type: if the expression's root type is `generic` (a `ratio`, or a `clip` of one), the candidate is
    `rob_z(expr, 90)`. A typed root (an input, or `clip` of a typed input) is used as is.
  - Caps: PySR `maxsize` and a post-filter keep the expanded AST at ≤ 7 nodes and ≤ 3 free numeric parameters. For
    example, `rob_z(ratio(rob_z(a, w₁), rob_z(b, w₂)), 90)` has 6 nodes and 3 parameters.
  - Polarity: `momentum`, because the fit is monotone increasing in the predicted return.
  - Legs: one leg, the campaign's instrument, weight 1, hedge `none`. A basket campaign is refused (`pysr-single-leg`).
  - Thresholds: the default per root type.
- **Conversion.** Each Pareto expression → expanded, typed AST → series snapshot check → `dsl.parse` → campaign match
  → similarity → `zone1` `dsl_eval` job with `initiator = 'pysr'` and `jobs.pysr_run_id`. Any rejection goes to
  `dsl_rejections` (`initiator = 'pysr'`). An off-grid constant is rejected (`off-grid`). With `--round-to-grid`, the
  nearest-grid expression becomes a **separate** candidate flagged `rounded_from_pysr` that passes every gate and is
  its own trial; PySR's loss for the unrounded form is never reported for it.
- **Accounting.** `pysr_runs(seq, run_id UNIQUE, plan_id, job_id UNIQUE, inputs_sha256, panel_sha256, pysr_version,
  julia_manifest_sha256, seed, n_pareto, n_proposed, n_rejected, created_utc, prev_digest, digest)` (v5). Every
  enqueued candidate is a trial like any other; Pareto members that are not proposed are listed in the run's
  result file.

---

## (c) Multiple-testing accounting and promotion dossiers

### Prescreen runs in `N_eff` (C8)

`N_eff_z1 = K_onc_z1 + n_unknown_z1 + n_excluded_z1 + n_prescreen_runs_z1`, clamped to `[1, N_raw_z1 +
n_prescreen_runs_z1]`.
- Each completed `prescreen_runs` row of the plan counts as one unseen look: a feature selection whose outcome is not
  a strategy return series.
- `pysr_runs` are not added, because every candidate they produce is already a trial.
- Zone-2 and Zone-3 reports record `n_prescreen_runs_z1` in `n_eff_ref_json`. `[STEP-7 SYNC]`

### Romano–Wolf stepdown — `api/analytics/backtest/validation/romano_wolf.py` (worker only)

- **Two families per dossier**, both required by the gate (owner answer 4):
  - **Zone-1 family:** every `completed` `zone1` trial of the plan (all campaigns) on the common window (Step 6
    rule, `T ≥ 60`). This controls the FWER across the whole discovery search, so a candidate that is alone in
    Zone 2 is still tested against everything searched.
  - **Zone-2 family:** every candidate with a `completed` `zone2` trial of the plan, on Zone-2 out-of-sample days.
    `n_zone2_family` is recorded; with 1 member it is a single test, never presented as more.
- **Missing returns.** `n_unknown` trials have no returns and cannot enter the bootstrap. A family with
  `n_unknown / N_raw > 0.10` is marked `incomplete-family`, which fails the gate.
- **Statistic.** `t_i = SR̂_i · √T`. The zero-variance guard is applied independently to the observed sample
  (`std_i ≤ 1e-12 ⇒ t_i = 0.0`) and to **each bootstrap draw `b`** (`std_{i,b} ≤ 1e-12 ⇒ t_{i,b} = 0.0`). A flat column,
  one ruined on day one, or a sparse one whose resampled blocks are all zero therefore never puts NaN or inf into a
  `max`. Non-finite returns are rejected upstream
  by Step 6.
- **Bootstrap.** Circular block bootstrap of the `T × N` matrix, with the same block indices for every column; block
  `⌈T^{1/3}⌉`, `B = 2,000`, fixed seed. Bootstrap statistics are re-centred on the observed `SR̂_i`.
- **Stepdown** (Romano–Wolf 2005). Order the statistics descending. At step `j`, `c_j` is the `(1 − α)` quantile of the
  max over the not-yet-rejected set. Adjusted p-values come from the same max distributions and are made monotone.
- **When and where.** Synchronously inside `dossier_build` (no separate job). `romano_wolf_reports(seq, report_id
  UNIQUE, plan_id, zone, family_trial_ids_json, n_raw, n_unknown, n_family, common_days, method_json, results_json,
  incomplete_family, created_utc, prev_digest, digest)` (v5) rows are appended **before** the dossier file is
  written. Each report records the family as it stood at build time.
- **Budget.** `N ≤ 500`, `T ≤ 2,000`, `B = 2,000` in ≤ 2 min and ≤ 1 GB RSS.

### Promotion dossiers

**Triggers.**
- Revision 1: `research_worker.py` enqueues `dossier_build` for the candidate in the same transaction that appends a
  `zone2_validate` report.
- Revision 2: it enqueues `dossier_build` in the transaction that appends a `zone3_holdout` report.
- Repair: the owner CLI `python -m api.scripts.zone_plan dossier --plan P --candidate C --revision 1|2` is
  idempotent and enqueues only when that revision's row is missing and no build job is active.
- No route enqueues anything.

**Build (`dossier_build`, worker, deterministic; every Zone-2 candidate gets one, so no selection is hidden).**

1. Job row `zone = zone2` (revision 1) or `zone3` (revision 2), which gives it the owner-scoped ledger reader for that
   candidate.
2. Romano–Wolf for both families (above), appended first.
3. **Sensitivity audit (read-only)**, through `gateway.narrow('zone1')` (C10):
   - Every AST parameter moves one grid step down and up (all combinations, ≤ 27 points; an edge parameter uses the
     steps that exist).
   - Each point is a synchronous Step 5 replay over the Zone-1 period, of the **headline cell only** (taker × 1),
     not the full cost ladder.
   - The results form a plateau matrix stored **only inside the dossier file**. No `trials` row, no job, no
     similarity check (the points are never candidates), no selection, and no change to `N_eff_z1`: the candidate was
     frozen before Zone 2.
   - Roadmap §5.4's ±20% becomes grid neighbours because off-grid values do not exist.
4. Compose the content: the five roadmap §5.4 sections below, plus `gate_json`.
5. Write `<SCREENER_DATA_ROOT>/research/dossiers/<dossier_id>.dossier.json` with `cache._atomic_write_bytes`, after
   checking that the path does not exist. `dossier_id` is a new UUID4, so an existing file is never overwritten and a
   crash leaves no truncated file.
6. In `BEGIN IMMEDIATE`, append `dossiers(seq, dossier_id UNIQUE, plan_id, candidate_hash, revision, prev_dossier_id,
   file_sha256, content_sha256, gate_json, created_utc, prev_digest, digest, UNIQUE(plan_id, candidate_hash,
   revision))`. If the unique constraint fires (a concurrent build won), unlink this file. Nothing is ever repaired.

**Sections (roadmap §5.4).**
1. Mechanism, counterparty and falsification criteria (from `proposals`, or "owner-written" for human trials).
2. Causal availability and vintage audit: per leaf `vintage_class`, calendar class, carry limit and median knowledge
   lag (from the plan snapshot); a refusal note for any `mutable_warning` input.
3. Statistical proof pack: Zone-1 vs Zone-2 Rank IC/ICIR, CPCV path fan and walk-forward, DSR with `N_raw` and
   `N_eff_z1`, the Zone-1 PBO distribution, both RW adjusted p-values with family sizes, price / funding / fee PnL
   split and breakeven slippage in bps (Step 5).
4. Sensitivity plateau (step 3 above), shown as a heatmap.
5. Failure modes: the worst three drawdown episodes and the weakest volatility/liquidity regimes from Step 6 regime
   attribution on Zone-2 returns. Revision 2 adds the Zone-3 report with the same breakdown.

**Gates (`gate_json`, computed, not a decision).**
- **Revision 1:** `DSR(N_eff_z1) ≥ 0.95`; Zone-1 `PBO ≤ 0.25`; Zone-1-family RW `p ≤ 0.05`; Zone-2-family RW
  `p ≤ 0.05`; neither family `incomplete-family`; no `mutable_warning` input.
- **Revision 2:** Zone-3 `ruined = 0` and Zone-3 daily Sharpe `> 0` (net of the Step 5 headline costs), plus the
  Zone-3 DSR with `N_eff_z1` reported (shown, not gated).

**Owner decisions.**
- Table: `dossier_decisions(seq, decision_id UNIQUE, dossier_id, decision, note ≤ 2,000, decided_utc, prev_digest,
  digest)`.
- They are appended only through `POST /api/research/dossiers/{id}/decisions` (single owner over Tailscale, D-1),
  with `expected_last_digest` for optimistic concurrency and the dossier file's hash re-checked first.
- Revision 1 allows `approve_zone3 | rejected | archived`. `approve_zone3` with any gate item failing ⇒ 409
  `gate-not-met`.
- `zone3_unlock` (Step 7 CLI + TTY) additionally requires an `approve_zone3` decision (C9). The page never unlocks.
- Revision 2 allows `approved_for_paper | rejected | archived`. `approved_for_paper` with a revision-2 gate item
  failing ⇒ 409 `gate-not-met`.
- A decision is final for its revision. A change of mind needs a new revision built by the worker.

**Effects of `approved_for_paper`:** it records a decision, and nothing reads it in Step 8. Steps 9–11 decide under
D-42 and their own approvals. No research module or `research.py` imports `direction_store`,
`api.analytics.direction.mutate` or an execution package, or names `history.sqlite3` / `exec_ledger` (S8-G7).

**Tamper detection without stalls.**
- `verify()` (Step 6) also re-hashes dossier files against `file_sha256`.
- `mysite-api` caches the verify result in memory, keyed by every chain head `(table, max_seq, head_digest)`, so a
  page load re-verifies only when a chain moved.
- `GET /api/research/dossiers/{id}` and `POST …/decisions` always re-hash that one dossier file.
- A missing or altered file ⇒ `LedgerIntegrityError('dossier')`: dossier sections show `unavailable`, decisions
  return 503 `ledger-integrity`, and the file is preserved.

**Never in the repo:** `.gitignore` gains `**/dossiers/` and `*.dossier.json`; nothing matching them is tracked.

### Schema 4 → 5 (`experiments_queue.ensure_schema`, sequential and idempotent; raise moves to `> 5`)

- **New tables:** `proposals`, `pysr_runs`, `romano_wolf_reports`, `dossiers`, `dossier_decisions` (append-only,
  triggers, chains).
- **Nullable columns:** `jobs.initiator`, `jobs.proposal_id`, `jobs.pysr_run_id`; `dsl_rejections.initiator`. Step
  7's NULL-omitting digest rule covers them. `zone_plans.series_meta_snapshot_json` and `series_meta_sha256` belong to
  Step 7's v4 (C10).
- **Job kinds:** `pysr_search` (runner-claimed only, never claimed by the worker) and `dossier_build`.
- `SQLITE_CONNECT_ALLOWLIST` and `DUCKDB_CONNECT_ALLOWLIST` are unchanged. `[STEP-6/7 SYNC]`

---

## (d) `/research` router and page

### API (`api/routers/research.py`, `api/models/research.py`)

Registered in `PAGE_ROUTER_CONTRACTS` as `"research.py": {"domains": ("research_lake",), "health_files":
("models/research.py",)}`. Imports allowed: FastAPI, pydantic, `api.data.experiments_queue`, `api.data.trial_ledger`
(readers, `verify_cached`, `append_dossier_decision`), `api.analytics.chart_health`. Never imported: `catalog_store`,
`zone_gateway`, `llm_discovery_client`, `llm_client`, anything under `api.analytics.research` or `validation/`. No
lake access, so there is no M7 interaction.

| Method and path | Effect | Errors |
|---|---|---|
| `GET /api/research` | Worker heartbeat/toggle, zone plans (boundaries, seal start, shared seal), counts per zone, cached `verify()` state, `chart_health`. | — |
| `GET /api/research/plans/{id}/prescreen` | Prescreen runs and cluster leaders (hash-checked `result_json`). | 404 |
| `GET /api/research/plans/{id}/proposals` | Proposals with mechanism text, `ast_canonical` (pretty-printed tree), legs, trial status, and rejections with codes and initiator. | 404 |
| `GET /api/research/plans/{id}/ledger` | Audit view: every trial (all zones, all initiators), chain heads, cached `verify()` result, `N_raw`, `N_eff_z1` breakdown. | 404 |
| `GET /api/research/dossiers/{id}` | Dossier content (file re-hashed against `file_sha256`) plus its decisions. | 404; 503 `ledger-integrity` |
| `POST /api/research/dossiers/{id}/decisions` | `_json` body `{decision, note, expected_last_digest}`; appends one decision under the state machine. | 400; 409 `gate-not-met`, `invalid-transition`, `stale`; 503 `ledger-integrity` |

No route enqueues a proposer run, PySR, Zone-2, Zone-3 or dossier job, and none unlocks Zone 3. No route ranks
candidates by a statistic; the default order is `created_utc`. Responses carry `ingest_cutoff`, `code_commit` and
`candidate_hash` and are headed "Hypothetical research result" (D-40).

### Page (`web/app/research/page.tsx`, `web/components/research/`)

- `ResearchWorkbench.tsx` mounts `<FreshnessStrip />`. Panels:
  - `ZonePlanPanel`;
  - `PrescreenTable`;
  - `ProposalList`: mechanism first, then the AST tree, legs, and polarity in long / short wording;
  - `LedgerAudit`;
  - `DossierView` with `DossierDecision`: buttons only for transitions the state machine allows; the Zone-3 section
    says "Unlock at the PC terminal: `python -m api.scripts.zone3_unlock …`".
- Charts `CpcvFanChart.tsx`, `SensitivityHeatmapChart.tsx`, `DrawdownEpisodesChart.tsx` and `IcComparisonChart.tsx`
  each mount `<ChartStatus />`. Also `web/lib/api/research.ts` and `web/lib/types/research.ts`.
- Vocabulary: positive / neutral / negative, long / short, maker / taker. No `LABEL_PATTERN` word appears in source
  (C7). Model-written text is rendered as plain text, never as HTML or Markdown links.
- One nav entry in `web/components/shell/AppNav.tsx`; `/research` added to `web/e2e/route-inventory.ts`.

---

## (e) Governance sync, files, non-goals and the Hard Exit Gate

### D-41 / D-40 governance sync note (applied to `governance-d39-d42-draft.md` on 10-12-26; recorded in `decisions.md` with D-41)

| Tag in the draft | Resolution |
|---|---|
| D-41 `[ROADMAP CHECK §5.2–5.3, §8.3: whether iterative search fits the D-38 free-plan ceiling…]` | It does not (C2). Discovery uses Groq free (`openai/gpt-oss-120b`), already allowlisted; Cloudflare is refused for discovery (owner answer 2). |
| D-41 `[ROADMAP CHECK §5.2, §8.3]` (PySR) | Optional `--group discovery` (`pysr` 2.7.x), separate owner CLI, offline pre-provisioned Julia, Zone 1, typed DSL mapping ((b)); install deferred (owner answer 3). |
| D-41 `[ROADMAP CHECK §5.3]` (trial ledger) | Step 6 `experiments.sqlite3`; RW and prescreen accounting per (c). |
| D-41 `[ROADMAP CHECK]` sub-budget size | Groq: ≤ 18 calls/day on gpt-oss-120b plus a shared ≤ 10 overflow on qwen3.8-27b (Step O r2.3 A6, owner 22-12-26; was ≤ 20, ≤ 40 if shared with narrative), ≤ 5.5K tokens/call and ≤ 63K tokens/day, ≥ 60 s apart; zero Cloudflare neurons. |
| D-41 "Consequences: two provider-host homes" | One host home (`llm_client.py`); `llm_discovery_client.py` is the one added importer (owner answer 1). |
| D-41 "Alternatives: paid provider (rejected: D-38)" | Unchanged; Groq free is not paid. D-41 records Groq as the discovery provider (amendment approved, owner answer 2). |
| D-40 `[ROADMAP CHECK §4.3: route names and the workbench's scope]` | `/research` confirmed by roadmap §5.4 and this SPEC; `/workbench` is defined by the Step 3 spec (resolved 21-12-26). |
| D-40 `[ROADMAP CHECK §3, §4.3: final transform list]` | For research routes: Step 2 r3's feature-op registry plus Step 7's C1 additions. The Quant Mode subset is defined by the Step 4 spec (resolved 21-12-26). |
| D-40 label allowance for `/backtest`, `/research` | Not needed; Steps 6 and 8 take none. |
| D-42 `[ROADMAP CHECK]` (§6 venues, sleeves, limits) | Out of scope here; resolved by the Step 9 to 11 specs. |

D-41 is recorded in `decisions.md` before Step 7 EXECUTE (Step 7 owner answer 5), with this table applied. D-40 must
be approved before Step 8 EXECUTE, because `/research` relies on it.

### Guards (new `api/tests/tooling_guards/test_research_discovery.py`, plus listed edits)

1. **Process boundary.**
   - The worker's transitive imports (subprocess `import api.scripts.research_worker`) contain none of
     `api.data.research.llm_discovery_client`, `api.data.attention.llm_client`, `httpx`, `juliacall` or `pysr`.
   - An audit-hooked run of `dsl_eval`, `prescreen`, `dossier_build` and the Step 7 zone jobs records no
     `socket.connect`.
   - `llm_discovery_client.py` and `discover_propose.py` import none of `catalog_store`, `zone_gateway`, `duckdb`,
     `api.analytics.backtest.data` or `research_worker`.
   - `run_pysr.py` imports no network root and no LLM module.
   - Neither CLI is referenced by a router, supervisor job, the worker, a scheduled-task script or a workflow. Only
     `deploy/run-discover-propose.ps1` launches the proposer.
2. **One sender, one added importer.**
   - Only `llm_onboarding_bot.py`, `llm_onboarding_validate.py` and `api/data/research/llm_discovery_client.py`
     import `api.data.attention.llm_client`.
   - Step 7 check 1's research network set gains `api.data.attention.llm_client`, with exactly that one allowance.
   - `find_provider_host_leaks` is unchanged.
   - `find_llm_subprocess_or_git` also globs `api/data/research/**`, `api/scripts/discover_propose.py` and
     `api/scripts/run_pysr.py`.
   - `find_llm_tests_without_deny_network` also globs `api/tests/data/research/test_llm_discovery*.py`.
   - The overlay-location test also covers the discovery state, dossier and Julia directories.
3. **Zone-1-only context.** SQL text in `Zone1LedgerView` touches only the allowed tables and zone values. Planted
   canary strings in Zone-2/3 rows and the report, RW and dossier tables never appear in a built context.
4. **Discovery group isolation.** `pysr` and `juliacall` appear only under `[dependency-groups] discovery`; the
   default lock root does not reach them; `import api.main`, the worker and the default test run load neither.
5. **Dossier and decision isolation.** No research module or `research.py` imports `direction_store`,
   `api.analytics.direction.mutate` or an execution package, or contains `history.sqlite3` / `exec_ledger`. No
   `*.dossier.json` is tracked, and the ignore lines are present.
6. **`/research` page rules.** Covered by the unchanged `PAGE_ROUTER_CONTRACTS` mechanism,
   `freshness-coverage-guard.test.ts` and `test_perp_label_scope.py`.

Each check has a planted violation that fails red.

### Touched (Step 8)

- **New (API and scripts):** `api/data/research/llm_discovery_client.py`;
  `api/scripts/{discover_propose,run_pysr,discovery_setup}.py`;
  `api/analytics/research/{proposer_context,pysr_mapping,dossier}.py`;
  `api/analytics/backtest/validation/romano_wolf.py`; `api/routers/research.py`; `api/models/research.py`;
  `api/data/llm_discovery.json` (owner file, `mode: "off"`); `deploy/run-discover-propose.ps1`.
- **New (web):** `web/app/research/page.tsx`; `web/components/research/*`; `web/lib/api/research.ts`;
  `web/lib/types/research.ts`.
- **New (tests):** `api/tests/data/research/test_llm_discovery_client.py`;
  `api/tests/analytics/research/test_{proposer_protocol,pysr_mapping,romano_wolf,dossier}.py`;
  `api/tests/analytics/research/test_pysr_live.py` (needs `--group discovery`);
  `api/tests/routers/test_research_router.py`; `api/tests/tooling_guards/test_research_discovery.py`;
  `web/components/research/__tests__/*`.
- **Modified (API):**
  - `api/main.py`: the router include;
  - `api/pyproject.toml` and `uv.lock`: the `discovery` group;
  - `api/data/experiments_queue.py`: v5 and the job kinds;
  - `api/data/trial_ledger.py`: `Zone1LedgerView`, new appenders, dossier file verify and the cached verify
    `[STEP-6/7 SYNC]`;
  - `api/data/research/zone_gateway.py`: `narrow('zone1')` and `run_pysr.py` as the second `open_for_job` caller
    (C10) `[STEP-7 SYNC]`;
  - `api/scripts/zone_plan.py`: the metadata snapshot at `create` and the `dossier` subcommand `[STEP-7 SYNC]`;
  - `api/scripts/zone3_unlock.py` (C9) and the Zone-2 report's `N_eff_z1` (C8) `[STEP-7 SYNC]`;
  - `api/scripts/research_worker.py`: `dossier_build` and the triggers at the end of `zone2_validate` /
    `zone3_holdout`.
- **Modified (deploy):** `deploy/_common.ps1` (`Import-LlmKeys -Names`, default unchanged) and the
  `set-llm-keys.ps1` comment.
- **Modified (guards):** `api/tests/deploy/test_deploy_config_shape.py` (`test_llm_keys_isolated_to_narrative_bot_only`:
  see "Audit fixes"); `api/tests/tooling_guards/test_freshness_coverage_guards.py` (the `PAGE_ROUTER_CONTRACTS`
  entry, one line in the shared importer allowlist, and the glob extensions in guard 2); `api/tests/tooling_guards/test_research_firewall.py` (check 1 set and
  allowance, `open_for_job` callers).
- **Modified (web and repo):** `.gitignore`; `web/components/shell/AppNav.tsx`; `web/e2e/route-inventory.ts`;
  `web/lib/__tests__/freshness-coverage-guard.test.ts` only if PLAN finds that discovery of `*Chart.tsx` does not
  reach `web/components/research/` (then the four charts are listed explicitly).
- `scripts/pc-sync/sync-main.ps1` is not touched in Step 8 (install deferred).

### Strictly untouched

`api/data/attention/llm_client.py`, `llm_onboarding_settings.py`, `api/data/llm_onboarding.json` and every narrative
module; `PROVIDER_HOSTS`, `LLM_CLIENT` (other steps do add hosts: R4a and 8A); every monitoring router, page and component; `api/data/catalog_store.py`, lake
writers and datasets; the worker's service registration and lifecycle; `direction/history.sqlite3` code paths;
`SQLITE_CONNECT_ALLOWLIST`, `DUCKDB_CONNECT_ALLOWLIST`; `test_perp_label_scope.py`, `test_approval_store_guard.py`,
`test_import_boundary.py`; `.github/**`.

### Step 8 non-goals

- Steps 3–4 (charting, Quant Mode, `/workbench`, shortcuts) and Steps 9–11 (execution, allocator, NautilusTrader,
  paper sleeves, anything that reads `approved_for_paper`).
- Telegram or any notification; scheduled or unattended proposer or PySR runs; any automatic promotion.
- New DSL operators or sub-daily DSL.
- An LLM that sees Zone-2/3 data or metrics, or that writes code, files or settings.
- Cloudflare or a paid provider for discovery; a Zone-3 unlock from the web.
- Installing Julia/PySR on the PC in Step 8.

### Hard Exit Gate (all must pass; numbers are measured)

| Gate | Test | Pass condition |
|---|---|---|
| S8-G1 Process boundary | `test_research_discovery.py` | Guard 1 green with planted violations red. |
| S8-G2 Discovery client | `test_llm_discovery_client.py` (`deny_network` + `httpx.MockTransport`) | No real socket in any test; bad file ⇒ `off`; a `cloudflare` provider or `openrouter.ai` ⇒ invalid; `daily_neuron_cap` internally 9,999 and 50 mock Groq calls spend 0 neurons with no `neuron-cap` refusal; the 19th call of a day ⇒ `budget-exhausted` before send; the 4th call of one run ⇒ `item-cap`; a schema-failure retry is sent ≥ `min_seconds_between_calls` after the first send (fake clock); a built request never exceeds 9,000 prompt chars + 2,500 `max_completion_tokens`; an answer whose `finish_reason` is not `stop` is never parsed; a `daily_call_budget` above 18 is refused; errors carry fixed codes and `redact()` removes planted key values; narrative's `budget.json` is never opened (audit hook); guard 2 green. A Pester or PowerShell test shows `Import-LlmKeys -Names @('groq_api_key')` sets only `GROQ_API_KEY` and the call without `-Names` is unchanged. |
| S8-G3 Protocol | `test_proposer_protocol.py` | Context ≤ `prompt_char_cap` and deterministic (same ledger ⇒ same `context_sha256`); planted Zone-2/3 canaries absent; a tampered `prescreen` `result_json` is skipped with `ledger-integrity`; `dsl.parse` runs from the plan snapshot with no lake import (guard); each rule (schema, `series-not-in-plan`, grammar, caps, calendar, `mechanism-inconsistent`, legs, `campaign-mismatch`, similarity incl. within one run) rejects with its code and one `dsl_rejections` row (`initiator = 'llm_agent'`); an accepted proposal has its `proposals` row before its job; the trial's `initiator` comes from the job column even when parameters claim otherwise. |
| S8-G4 PySR | `test_pysr_mapping.py` (default CI, pure Python, no Julia) and `test_pysr_live.py` (PC gate, `--group discovery`) | Default CI: a missing manifest or offline variable ⇒ `julia-not-provisioned` before any `juliacall` import; conversion of 30 hand-written PySR expression trees yields the expected typed ASTs (generic roots wrapped in `rob_z(·, 90)`, ≤ 7 nodes, ≤ 3 params, polarity `momentum`, single leg); a basket campaign ⇒ `pysr-single-leg`; off-grid ⇒ rejected; `--round-to-grid` ⇒ separate flagged candidate; `pysr_runs` row before any enqueue; converted ASTs pass the Step 1 canary. Live: same seed ⇒ identical Pareto front; every converted AST evaluated by Step 2 ops equals PySR's prediction within 1e-9 before the root wrap (NaN positions identical); the run opens no socket (OS-level check on the PC); `import api.main` and the worker load no `juliacall`. |
| S8-G5 Romano–Wolf | `test_romano_wolf.py` | 1,000 seeded families of `N = 20` under the global null (pairwise correlation 0.5, AR(1) 0.2, `T = 750`): empirical FWER at `α = 0.05` in `[0.03, 0.07]`; 3 planted effects (SR 0.15/day) each rejected in ≥ 80% of families; adjusted p-values monotone; equal to a slow reference within 1e-12 on 5 fixtures; same seed ⇒ identical; a family containing a constant-return column, a column ruined on day 1, and a sparse column (10 active days of 750) whose bootstrap draws include all-zero samples gives finite p-values for every member (those draws at `t = 0.0`); `incomplete-family` when `n_unknown / N_raw > 0.10`; a 1-member Zone-2 family reports `n_family = 1`; `N = 500, T = 2,000, B = 2,000` ≤ 2 min, ≤ 1 GB. |
| S8-G6 `N_eff` with prescreen | `test_zone_validation.py` (Step 7 file, extended) | Step 7's 44-trial fixture plus 2 prescreen runs ⇒ `N_eff_z1 = 12`, listed in `n_eff_ref_json`; a full `dossier_build` (incl. 26 headline-cell sensitivity replays, call spy: no other cost cell) leaves `N_eff_z1`, the trial count and every chain except `romano_wolf_reports`/`dossiers` unchanged. |
| S8-G7 Dossiers | `test_dossier.py` | `zone2_validate` completion enqueues exactly one revision-1 build and `zone3_holdout` one revision-2 build; the CLI repair is idempotent; RW reports precede the dossier row; a dossier exists for every Zone-2 candidate; a crash injected mid-write leaves no file at the final path; a concurrent second build loses on the unique key and removes its file; flipping one byte ⇒ dossier routes 503 and decisions 503; triggers block `UPDATE`/`DELETE`; every invalid transition 409; `approve_zone3` with any revision-1 gate item failing ⇒ 409; `approved_for_paper` with Zone-3 `ruined = 1` or Sharpe `≤ 0` ⇒ 409; `zone3_unlock` without `approve_zone3` refuses; the sensitivity matrix is in the file and no `trials` row was added; audit hook during build and decision opens no `history.sqlite3`, `exec_ledger` or `cache/` path; guard 5 green. |
| S8-G8 Schema | `test_experiments_queue.py` | `v0 → v5` … `v4 → v5` from either process, schema-identical to fresh v5, idempotent, racing-safe, `SchemaVersionError` on v6; a v4 ledger with 1,000 rows per table verifies unchanged after migration; the worker never claims a `pysr_search` job. |
| S8-G9 Router and page | `test_research_router.py`, `freshness-coverage-guard.test.ts`, `test_perp_label_scope.py`, web unit tests | Router registered and `chart_health` present; GET routes open no lake connection; with 10,000 trials and 200 dossiers, `GET /api/research` p95 < 100 ms after the first call (verify cached), and re-verifies only after a chain moves; the only POST is decisions; injected `<script>` and `[x](javascript:…)` in mechanism text stay inert; `/research` mounts `<FreshnessStrip />`, the four charts mount `<ChartStatus />`; label scope lists unchanged and green. |
| S8-G10 No regression | full `api/tests/tooling_guards/`, Steps 1, 2, 5, 6, 7 suites, web tests | All green; narrative LLM tests green and not edited by Step 8 (owner decision 14-12-26, log S8-04; narrative slices A and B change them on their own); no monitoring router/page changed; allowlists unchanged; the default `uv sync --project api` environment is identical to before (package list diff empty). |

---

## Owner answers (j, 09-12-26)

1. **One host home (C1).** Confirmed: `llm_discovery_client.py` sends through the untouched `llm_client.py`; the
   importer guard is the D-41 addition.
2. **Discovery provider (C2).** Approved: Groq free (`openai/gpt-oss-120b`) as a D-41 amendment; narrative's 9,000
   Cloudflare neurons stay untouched; per-call budget lowered under 8K TPM ((a)).
3. **PySR on the PC.** Deferred: ship the spec, the `discovery` group pin (`pysr==2.7.3`), offline guards and
   pure-Python mapping tests; install Julia/PySR only once the LLM loop has real Zone-2 candidates.
4. **Promotion gates.** Confirmed: `DSR ≥ 0.95`, Zone-1 `PBO ≤ 0.25`, RW adjusted `p ≤ 0.05` on both the Zone-1 and
   Zone-2 families, unknown share ≤ 10%, plus the revision-2 Zone-3 check (`ruined = 0`, Sharpe `> 0`).

No open questions remain.

## Narrative sync log (14-12-26)

Checked against `origin/main` 5d4b4b7e (full 5d4b4b7e4ab030b571f1b6d952a4dd00de466750). Slice A = PR #289, merge commit 91eb1ed5 (pre-slice-A parent 5c391563). Slice B (branch `claude/narrative-onboarding-followup-b`, PLAN-B 13-12-26) is planned, not built, so class 3 rows describe the plan and must be rechecked after it merges. Class: 1 resolved by slice A, 2 unchanged by slice A and still pending Pair Trading or slice B, 3 affected by slice B, 4 real conflict or needed spec change. Summary and recheck list: `quant-platform-step1_09-12-26/narrative-sync_14-12-26.md`. The status line is unchanged.

| ID | Where (section, line) | Class | Fact on main | Effect on this step |
|---|---|---|---|---|
| S8-01 | Facts F3, l.67 and C2, l.51 (no inline tag) | 1 | `llm_onboarding_settings.py`: `FREE_NEURONS_PER_DAY = 10_000` at :25 (unchanged line), `INT_KEYS` `daily_call_budget` (0, 100), `per_coin_call_cap` (1, 5), `daily_neuron_cap` (0, 9,999). Slice A added only the optional keys `wikimedia_hourly_cap` and `pass_fallback_time` (`OPTIONAL_KEYS`, :34). `api/data/llm_onboarding.json` unchanged: mode `live`, providers cloudflare-qwen, cloudflare-gpt-oss, groq (`enabled: false`), `daily_call_budget` 20, `daily_neuron_cap` 9000. `llm_client.py` `DEFAULT_RESERVE = 1600.0` :47, `reserve` :148, `refusal` :152 (unchanged). | The 500-neuron headroom and Groq-only discovery argument stand. Discovery's own settings validator must not copy `OPTIONAL_KEYS` blindly. |
| S8-02 | Facts F4, l.68 `Import-LlmKeys` | 1 | `deploy/_common.ps1` unchanged by both slices: `Import-LlmKeys` at :994, called only by `deploy/start-narrative-bot.ps1:50`. Slice B keeps the bot launcher line and `start-narrative-bot.ps1` unchanged and only edits `deploy/run-attention-refresh.ps1`. | No change; the `-Names` parameter addition is still local to `_common.ps1`. |
| S8-03 | Facts F5, l.69 and S8-G2 globs | 1 | Guard names and anchors re-read: `find_provider_host_leaks` :419, `find_llm_subprocess_or_git` :437, `find_llm_tests_without_deny_network` :449, `test_provider_hosts_only_in_llm_client` :476, `test_llm_modules_no_subprocess_no_git` :485, `deny_network` at `api/tests/network_guard.py:11`. Importers of `llm_client` on main: `llm_onboarding_validate.py:15` (`schema_errors`) and `llm_onboarding_bot.py` (lazy, :59 and :351); slice A did not add one. | F5 is accurate. |
| S8-04 | Gate S8-G10, l.518 `narrative LLM tests unchanged and green` | 4 | Slice A modified 8 existing and added 7 `test_llm_onboarding_*` files (15 modified and 17 added test files in total); slice B plans to extend `test_llm_onboarding_run.py`, `_record`, `_branch_guard`, `_store`, `_telegram`, `_apply`, `_bot_loop`, `_status` and add six more. | NEEDED SPEC CHANGE (wording): 'unchanged' cannot be asserted against a moving main. Read it as 'green, and not edited by Step 8' (Step 8 edits none of them). A test that diffs the file list would fail as soon as slice B merges. |
| S8-05 | Budget state, l.133 overlay-location test | 3 | Slice B adds two approved files, `coin_metadata.json` and `pair_identity.json`, to `llm_onboarding_overlay.FILES` under the same `approved_dir()` (outside the checkout); `test_overlay_location_outside_checkout_and_git_add_paths` (:493) is unchanged by slice B. | Step 8's extension of that test to discovery directories needs no change. Recheck after slice B merges that the test still names `ov.approved_dir()` and the `FILES` tuple. |
| S8-06 | Shared Groq account, l.130-131 and D-41 sub-budget, l.407 | 2 | Narrative Groq provider stays `enabled: false`; slice B does not touch `llm_onboarding.json` (Unchanged by design) and adds no LLM call (enrichment is non-LLM). | Validator rule `discovery + narrative <= 40` stays dormant. Nothing to change. |
| S8-07 | Strictly untouched list, l.489 | 1 | `llm_client.py`, `llm_onboarding_settings.py`, `llm_onboarding.json`: Step 8 edits none of them; slice A edited the settings module before Step 8 starts. | No change. |


### Slice B merged, 1c6bb9fd

Checked 14-12-26 against the merged code (PR #294, merge 1c6bb9fd, includes the review fixes after 755e9c96). Merged code, not the plan. Tags above changed from `[SLICE-B SYNC]` to `[SYNCED 14-12-26 (slice B, 1c6bb9fd): ...]`.

| Item | Result | Effect |
|---|---|---|
| S8-03 | Guard anchors :419, :437, :449, :476, :485 unchanged (file not in the slice B diff). | Confirmed. Not executed here (`duckdb` missing). |
| S8-05 | `llm_onboarding_overlay.FILES` = (DEFINITIONS, DISCOVERY, HISTORY, COIN_METADATA `coin_metadata.json`, PAIR_IDENTITY `pair_identity.json`, TRENDS, WIKI, QUERIES), fixed apply order; `test_overlay_location_outside_checkout_and_git_add_paths` is still at :493 and unchanged. | Confirmed. Step 8's extension of that test is unaffected. |
| S8-G10 | Slice B edited `test_llm_onboarding_branch_guard.py` (adds PAIR_DELIVERY and a backlog-branch test) and added `test_llm_onboarding_gates.py` (167 lines). | Consistent with the owner decision: 'green and not edited by Step 8'. |

## Review log

| # | Severity | Finding (validator r1) | Resolution in r2 |
|---|---|---|---|
| 1 | CRITICAL | Sensitivity neighbours as trials fail the similarity gate, change `N_eff_z1` after Zone 2, and contradict the build's gateway scope. | Read-only audit through `gateway.narrow('zone1')`; matrix only in the dossier file; no trials, no selection, `N_eff_z1` unchanged (C10, S8-G6, S8-G7). |
| 2 | CRITICAL | The proposer cannot run `dsl.parse` or the `display_name` check without lake metadata. | `zone_plans.series_meta_snapshot_json` at plan creation, exposed as `Zone1LedgerView.series_meta`; `series-not-in-plan` (C10, S8-G3). |
| 3 | CRITICAL | `dossier_build` → `rw_run` circular wait; a 1-member Zone-2 family bypasses multiple testing; build trigger unstated. | RW runs synchronously in `dossier_build` and is appended first; Zone-1 and Zone-2 families both gated, `n_family` recorded; triggers at the end of `zone2_validate` / `zone3_holdout` plus an idempotent CLI (S8-G5, S8-G7). |
| 4 | CRITICAL | `ratio`/`clip` roots are `generic` (`untyped-signal-root`); worker self-exit breaks the Windows service restart. | PySR moved to the `run_pysr` owner CLI; inputs ≤ 2 nodes, generic roots wrapped in `rob_z(·, 90)`, polarity `momentum`, single campaign leg (C5, C10, S8-G4). |
| 5 | HIGH | Stale PySR version. | `pysr==2.7.3` (newest 2.7.x at PLAN), offline depot layout `[PLAN VERIFY]` (C6). |
| 6 | HIGH | 8K TPM vs a 7K call plus retry; no DPAPI key path; neuron-cap behaviour on Groq unverified. | 9,000 chars + 1,000 tokens ≈ 4K/call, pacing verified before every send incl. retry; `deploy/run-discover-propose.ps1` with `Import-LlmKeys -Names`; verified on `main` that Groq never has reserve history, so the discovery neuron cap is fixed at 9,999 and Cloudflare is refused (F2, (a), S8-G2). |
| 7 | HIGH | Prescreen scores live in `jobs.result_json`; no campaign check. | Join on `job_id` with `result_sha256` check; `--campaign` required and the contract is checked before `proposals` (F10, (a), S8-G3). |
| 8 | HIGH | No Zone-3 gate on `approved_for_paper`; zero-variance columns poison RW. | Revision-2 gate (`ruined = 0`, Zone-3 Sharpe `> 0`); `std ≤ 1e-12 ⇒ t = 0.0` (S8-G5, S8-G7). |
| 9 | MEDIUM | Full `verify()` per page load; truncated dossier files. | Verify cached by chain heads, the single dossier re-hashed per request; `cache._atomic_write_bytes` with a not-exists guard and a unique-key loser cleanup (S8-G7, S8-G9). |
| 10 | MEDIUM | `api/main.py`, the web guard and the default-CI PySR split. | `api/main.py` in Modified; the web guard conditional; `test_pysr_mapping.py` (default CI) split from `test_pysr_live.py` (S8-G4). |
| r2-1 | MEDIUM | Validator r2: zero-variance guard only on the full sample. | Guard applied per bootstrap draw as well; S8-G5 sparse-column case. |
| r2-2 | MEDIUM | Validator r2: sensitivity replays over the full cost ladder. | Headline cell (taker × 1) only; S8-G6 call spy. |
| r2-3 | — | D-41 governance sync. | Applied to `governance-d39-d42-draft.md` on `claude/quant-step1-specs` and merged forward. |

---

## Addendum MF-7b: momentum discovery and `/research/momentum` (approved with D-41 and D-44, validated with the MF spec r1.2)

Source: MF spec (`momentum-factor_14-12-26/momentum-factor_SPEC_14-12-26.md`, r1.2) sections 10 and 11. Status: approved;
owner Q2 = A (14-12-26); D-44 approved 14-12-26.
- A discovery campaign may name the momentum campaign's universe as its basket source; its trials count in that
  campaign's `N_eff`, never in a fresh one. CTREND-style composites are an allowed domain under Step 7's caps.
- `/research/momentum` is a sub-route of this step's `/research` (D-40, D-44), with its own router
  `api/routers/research_momentum.py` registered under the `research_lake` domain. If Step 8 has not merged when MF-6
  starts, MF-6 registers the domain itself. Same vocabulary rules (no `LABEL_PATTERN` word; long / short, maker /
  taker), same "Hypothetical research result" header, a non-dismissable governance strip.
- Gates: MF spec AC-MF-30..AC-MF-34 and AC-MF-38.

## Note: Step 8A (15-12-26)

`step-08a-research-agent-spec.md` (r1.3.1, D-46 approved 18-12-26) builds a scheduled research agent on this step.
It lifts two non-goals here for Step 8A only (scheduled proposer runs; a paid provider), adds initiator
`research_agent`, schema 6, `Zone1LedgerView` readers and a Zone-2 budget gate item. Every change is tagged
`[STEP-8 SYNC]` there; this step's own scope is unchanged.

r1.2 (16-12-26, owner review) adds: the Zone-2 Romano-Wolf run uses more draws (`B_z2`; the formula of r1.3 below holds) so the
Bonferroni item `p ≤ α/M` is not decided by Monte Carlo noise (other runs keep `B = 2,000`); `zone2_budget` in
`gate_json` records `B_z2`; agent marks carry `lineage_id`; job kind `zone1_profile`; a shadow ledger beside the
placebo ledger; every Groq call of the agent stays within this step's client caps, with its own daily quota.

r1.3 (18-12-26, owner audit) adds: `B_z2 = max(10,000, ceil(100·M/α))` (24,000 at `M = 12`) and the Zone-2 block
capped at 10. gpt-oss-120b on Groq always reasons, and its reasoning very likely counts inside the completion limit,
so this step's former `max_tokens` 1,000 default risked empty or cut JSON (fixed 22-12-26 in (a)). Step 8A sends
`reasoning_effort: low`, `include_reasoning: false`, `max_completion_tokens` 2,500 and parses only on
`finish_reason == stop`; this step does the same since 22-12-26.

## Post-merge sync log (22-12-26, main 40987387)

Re-read after the Narrative and Pair Trading sections were merged. Where this log and an older sync log differ, this one
wins.

| Item | On main or decided | Effect |
|---|---|---|
| Groq split | D-48 amendment, owner 22-12-26 | Section (a), F12, S8-G2 and the D-41 table now say 18 calls, 63K tokens, 2,500 completion tokens, 60 s apart |
| Narrative Groq provider | Still disabled; Cloudflare cap still 9,000 neurons | C2 and F3 stand; discovery stays on Groq |
| One data root | `cache.require_single_root()` | `discover_propose.py`, `run_pysr.py` and `zone_plan.py` call it first |

Every `[SPIKE]`, `[PLAN VERIFY]` and `[STEP-n SYNC]` marker left in this spec is a check that the PLAN of this step runs
itself (step zero), against pinned versions or the merged code of an earlier step. If one fails, the fallback in the text
applies; where the text names none, the PLAN takes the stricter option and records it. None is a question for the owner.

## Audit fixes (22-12-26, checked against main 6e68b9db)

The owner had an agent audit the full set. Where this section and older text differ, this section wins.

| Point | Fix |
|---|---|
| S8-G2 | Now asserts 2,500 completion tokens, the same as section (a). |
| Key guard | `test_llm_keys_isolated_to_narrative_bot_only` refuses `Import-LlmKeys` in any other launcher. The PR that adds `run-discover-propose.ps1` adds that one file by name, and the test requires that its only call is `Import-LlmKeys -Names @('groq_api_key')` and that it never names a Cloudflare key. |
| `llm_client.py` "strictly untouched" | Means: this step does not edit it. O-1 (ledger) and R4a (Gemini host) have changed it before this step starts. This step sends through the ledger under the budget key `step8`. |
| Importers | `llm_discovery_client.py` is the one importer this step adds. All importers stand in one list, `LLM_CLIENT_IMPORTERS` in `test_freshness_coverage_guards.py`, created by O-1 (`step-O-audit-amendments_22-12-26.md`). |
| Second audit: laptop | `discover_propose`, `run_pysr` and `discovery_setup` run through `deploy/linux/owner-run` (ops (k)), never as root. |
| Step Q (approved 23-12-26): page | The page question of `/research`: "Which hypotheses wait for me, and where did they fail?" Its main surface is the dossier list. Its PLAN also writes the budget file of the page (Step Q section (b); rule in handover section 7). No change of scope. |
| Step V (approved 23-12-26) | `/research` gets the tab `/research/direction` with its own router `api/routers/research_direction.py` under the `research_lake` domain. It can come before this step; then Step V registers the domain itself, as MF-6 may. **The AI does not see market states, the table per state or any result of campaign T,** neither as a building block nor in a prompt nor as a starting idea. |
| Consistency check (23-12-26) | MF-7b, D-46 and D-44 are marked approved. The older of two formulas for `B_z2` is gone from the note on Step 8A. |
| Deep check (24-12-26) | (b): scikit-learn does not come only with PySR's group; Step 6's `purgedcv` already brings it into the worker. |
