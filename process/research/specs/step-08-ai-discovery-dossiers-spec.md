---
name: research:step-08-ai-discovery-dossiers-spec
description: "Step 8 SPEC of the quant-platform roadmap: an owner-triggered, short-lived discovery proposer process that calls LLM providers through the existing llm_client.py (no new provider-host home) with a discovery budget that can never touch narrative onboarding's Cloudflare neurons, a strict Hypothesis-to-AST JSON protocol fed only Zone-1 data, optional offline PySR in --group discovery mapped onto Step 7's DSL, Romano-Wolf stepdown and prescreen accounting, immutable hash-chained promotion dossiers (experiments.sqlite3 schema 4 -> 5), the /research router and page, the D-41 governance sync and the Step 8 hard exit gate."
keywords: step 8, ai discovery, llm_discovery_client, discover_propose, proposer process, network boundary, research worker, d-41, d-38, cloudflare free plan, neurons, groq, openrouter, budget, hypothesis to ast, mechanism statement, falsification criteria, candidate_ast, polarity, target legs, initiator llm_agent, pysr, julia, juliacall, juliapkg offline, --group discovery, symbolic regression, romano-wolf, stepdown, circular block bootstrap, fwer, n_eff, prescreen_runs, promotion dossier, dossier decisions, approved_for_paper, schema v5, /research router, research page, freshness strip, chart status, label scope
date: 09-12-26
revision: r1 (09-12-26)
status: DRAFT SPEC (no PLAN, no code). Depends on D-40 and D-41 approval and Steps 1 (r5), 2 (r3), 5 (r3), 6 (r2.2), 7 (r2.1).
---

# Step 8: AI discovery, multiple-testing accounting, promotion dossiers and `/research`

**STATUS: DRAFT SPEC (PENDING VALIDATE AND POST-MERGE SYNC).** No PLAN, no code. `[POST-MERGE SYNC]` tags are
re-read on `main` after the Narrative and Pair Trading merges; `[STEP-n SYNC]` tags against that step's merged code;
`[PLAN VERIFY]` items are checked during PLAN; `[OWNER]` items need j's decision (open questions).

## Summary

Step 8 lets a model **propose** and the owner **decide**, while nothing that talks to a network can read lake data.
(a) A short-lived **proposer process** (owner CLI) is the only place discovery LLM calls happen. It sends through the
existing `llm_client.py` (still the single provider-host home), sees only Zone-1 prescreen summaries, Zone-1 trial
statistics and prior `ast_canonical` strings, and turns each answer into a strictly validated proposal (mechanism,
falsification criteria, AST, polarity, legs) that must pass Step 7's DSL and similarity gates before it is enqueued as
a `zone1` job. The research worker stays network-free. Its budget can never spend narrative onboarding's Cloudflare
neurons. (b) **PySR** is optional and offline (`--group discovery`), runs in the worker on Zone 1 only, and its Pareto
front is converted into Step 7 ASTs that go through the same gates and ledger. (c) **Romano–Wolf** stepdown p-values
per zone family, an explicit rule for prescreen runs in `N_eff`, and **immutable promotion dossiers** with a
hash-chained owner decision trail (schema 4 → 5). (d) A **`/research`** router and page show zone plans, prescreen
leaders, proposals, the ledger audit and dossiers, and record owner decisions. Zone 3 stays CLI + TTY. Nothing here
changes a monitoring page, `direction/history.sqlite3` or any execution rule set.

## Source hierarchy and conflicts resolved

Order: (1) `main` @ `916f1a58`; (2) `process/context/{decisions,north-star,architecture}.md`,
`api/tests/tooling_guards/`, `web/lib/__tests__/freshness-coverage-guard.test.ts`; (3) `governance-d39-d42-draft.md`
(D-40, D-41), Step 1 r5, Step 2 r3, Step 5 r3, Step 6 r2.2 (`claude/quant-step6-validation-spec` @ `1776745e`), Step 7
r2.1 (`962d3079`); (4) roadmap §5.2, §5.3, §5.4, §8.3 only.

| # | Lower source says | Higher source says | Spec follows |
|---|---|---|---|
| C1 | D-41 draft and brief: `llm_discovery_client.py` is the one named addition to `test_provider_hosts_only_in_llm_client` ("two provider-host homes"). | `main`: `llm_client.py` is "the only module that talks to LLM providers (D-PLAN-7; provider-host invariant)" and `LlmClient` already takes an injected `Budget` (`llm_client.py:1, 257-268`). | `llm_discovery_client.py` sends **through** `llm_client.LlmClient` with its own settings and budget. Provider hosts stay in `llm_client.py` only, so the host guard is **unchanged**. The one named D-41 addition moves to a new importer guard: `llm_discovery_client.py` is the only new module allowed to import `api.data.attention.llm_client` ((a), S8-G2). Stricter than the draft. `[OWNER: confirm, open question 1]` |
| C2 | D-41 draft: discovery shares D-38's Cloudflare free plan with "a separate daily sub-budget". | `main`: `FREE_NEURONS_PER_DAY = 10_000` per account (`llm_onboarding_settings.py:25`); narrative `daily_neuron_cap = 9000` (`api/data/llm_onboarding.json`). | Cloudflare headroom for discovery is at most `10,000 − 9,000 − 500 = 500` neurons/day, about one call. Iterative search does **not** fit the free plan ((a) Provider and budget). The recommended path is the already-allowlisted, currently disabled Groq provider. `[OWNER: open question 2]` |
| C3 | Roadmap §5.3: ledger at `<root>/experiments/trials.sqlite3`. | Step 6 r2.2: `experiments.sqlite3`, `experiments_queue.py` sole opener. | Step 6. |
| C4 | Roadmap §5.4: human transitions in `<root>/research/promotions.jsonl`, replicating `confirmation_log.py`. | Brief: dossiers under `<root>/research/dossiers/` and `experiments.sqlite3` 4 → 5 via `experiments_queue.py`. | Brief. The chain semantics are Step 6's (per-table `prev_digest`/`digest`, triggers, `verify()`); the dossier body is a write-once file whose SHA-256 is chained ((c)). |
| C5 | Roadmap §5.2: PySR over "nonlinear combinations of 3–6 pre-screened features". | Step 7: DSL has 9 operators, no `+ − ×`; values off the grids are never snapped silently. | PySR operators are only the DSL's elementwise ops (`ratio`, `clip`), and its inputs are pre-built DSL sub-expressions. Any off-grid constant is rejected, or re-proposed as a **separate**, explicitly marked rounded candidate ((b)). |
| C6 | Roadmap §8.3: PySR "v2.7.2 Oct 2026". | PyPI mirror (cloudsmith) shows stable `1.5.9`; Zenodo shows `v2.0.0a2` (alpha, 16-05-26). | Pin the newest **stable** release at PLAN; no alpha. `[PLAN VERIFY: version, requires_dist, juliacall/juliapkg pins]` |
| C7 | D-40 draft: `test_perp_label_scope.py` gains a `/research` allowance. | Brief and Step 6 precedent: zero allowance if avoidable. | No allowance. Page code uses positive / negative, long / short; model-written text is runtime data, not source ((d)). |
| C8 | Step 7 r2.1: `N_eff_z1 = K_onc + n_unknown + n_excluded`; prescreen accounting deferred to Step 8. | Brief: specify how prescreen runs count. | `N_eff_z1` adds `n_prescreen_runs` (each run is one unseen look); prescreen runs are not in Romano–Wolf families (no return series) ((c)). `[STEP-7 SYNC]` |
| C9 | Step 7: `zone3_unlock` requires a completed `zone2` trial. | Roadmap §5.4: "Approve to Zone-3 Holdout" is a human state transition on the dossier. | `zone3_unlock` additionally requires an `approve_zone3` dossier decision for the candidate. `[STEP-7 SYNC]` |

## Facts on `main` and in validated specs that shape Step 8

| # | Fact | Consequence |
|---|---|---|
| F1 | `llm_client.py`: `httpx`, redirects off; `PROVIDER_HOSTS = ("api.cloudflare.com", "api.groq.com")` (`:42`); strict local JSON-schema parse, one retry on schema failure only; fallback to the next provider on 5xx, timeout, network error, 4xx, a non-Cloudflare 429, empty or truncated answers; a Cloudflare 429/4006 stops all calls for the UTC day; the call counter is incremented **before** each send; `neuron_bound()` (`:200`) bounds a call's cost; errors carry fixed codes only; `redact()` strips key values. `LlmClient(settings, transport, clock, sleep, env, budget)` (`:257`). | Reused as is; discovery passes its own `Settings`, `Budget(path=…)` and, in tests, an `httpx.MockTransport`. |
| F2 | `llm_onboarding_settings.py`: `daily_call_budget ∈ [0, 100]`, `daily_neuron_cap ∈ [0, 9,999]`; owner file `api/data/llm_onboarding.json`: mode `live`, providers `cloudflare-qwen` (`@cf/qwen/qwen3.8-27b`, 40,909 / 290,909 neurons per M in/out, `max_tokens` 10,000), `cloudflare-gpt-oss` (`@cf/openai/gpt-oss-120b`, 31,818 / 68,182, 2,000), `groq` (`openai/gpt-oss-120b`, **disabled**); `daily_neuron_cap` 9,000. D-38: "neuron cap 9000/day with a 14-call reserve" (the reserve is the largest cost of the last 14 calls, `RESERVE_WINDOW = 14`). | (a) budget math; Groq needs no new host. |
| F3 | `test_freshness_coverage_guards.py`: `find_provider_host_leaks` (hosts only in `LLM_CLIENT`, `openrouter.ai` nowhere incl. `api/data/*.json`), `find_llm_subprocess_or_git` (globs `api/data/attention/llm_*.py`), `find_llm_tests_without_deny_network` (globs `api/tests/data/attention/test_llm_*.py` for `deny_network(`), overlay-location test, `PAGE_ROUTER_CONTRACTS` + `find_unregistered_page_routers`, `SQLITE_CONNECT_ALLOWLIST`. `api/tests/network_guard.py:11` `deny_network(monkeypatch)`. | Extended globs (S8-G2); the host list and `LLM_CLIENT` are unchanged. |
| F4 | `test_approval_store_guard.py`: no `*.approval.json` tracked; `.gitignore` has `*.approval.json` and `**/approvals/`; stdlib-only gate modules; `_TOKEN = object()` not exported. | Dossier files follow the same "never tracked, ignored folder" pattern. |
| F5 | `test_perp_label_scope.py`: `LABEL_PATTERN` (`aggressive`, `delta neutral`/`delta-neutral`, `passive`, `bullish`, `bearish`) scanned in `web/app/`, `web/components/`, `web/lib/`, `web/islands/`, `api/routers/`, `api/models/`, `api/analytics/`, `api/data/`. | `/research` source avoids those words (C7). |
| F6 | `freshness-coverage-guard.test.ts`: every `web/app/**/page.tsx` mounts `<FreshnessStrip` (directly, layout, or root view component); every listed or discovered `*Chart.tsx` mounts `<ChartStatus`. | (d) page and charts. |
| F7 | `api/pyproject.toml`: `requires-python >= 3.12`; groups `dev`, `xreader` (never installed by default or in CI); CI runs `uv sync --project api`; CLAUDE.md: PC syncs use `uv sync --project api --frozen --group xreader`. | `discovery` group follows the `xreader` precedent; the PC sync command must name it or `uv sync` removes it ((b), open question 3). |
| F8 | Step 6 r2.2: ledger tables, file-drawer rule, `neff.py`, DSR `V = max(V_clusters, V_null)`, PBO via CSCV, `/backtest` router (`"backtest.py": {"domains": ("research_lake",), "health_files": ("models/backtest.py",)}`), `_json` POST pattern, no label allowance; Romano–Wolf deferred to Step 8 (C5 there). | Same patterns for `/research`; RW is new code here. |
| F9 | Step 7 r2.1: `ZoneGateway` with private `_ZONE_TOKEN`; zone jobs and plans; `candidate_hash`; Zone-2 contract with `n_eff_source = 'zone1_plan'`; DSL grammar, caps, leaf-grounded similarity (`> 0.70` rejected, all trials of the plan), `dsl_rejections`; `prescreen_runs`; check 1 "no network" in research packages with "Step 8 adds exactly one"; ledger reader API is gateway-scoped (Zone-1 callers see Zone-1 trials and every trial's `ast_canonical`). | Step 8 builds on these unchanged except the `[STEP-7 SYNC]` items (C8, C9, v5 columns). |
| F10 | Groq rate-limits page (retrieved 09-12-26): `openai/gpt-oss-120b` 30 RPM, 1K RPD, 8K TPM, 200K TPD; the page labels these base limits and points to the organisation's limits page. | Discovery request and daily token caps sit below them `[PLAN VERIFY: the account's actual free limits]`. |

---

## (a) LLM discovery client and process boundary — `api/data/research/llm_discovery_client.py`

### Which process may call a model

| Process | Network to LLM | Lake | Zone 2/3 data or metrics | Writes |
|---|---|---|---|---|
| **Proposer** (`python -m api.scripts.discover_propose`, owner-started, short-lived) | Yes, only via `llm_discovery_client` → `llm_client.LlmClient` | **Never** (imports no `catalog_store`, `zone_gateway`, `duckdb`, `api.analytics.backtest.data`) | Never (reads through `Zone1LedgerView` only) | `proposals`, `dsl_rejections`, `zone1` `dsl_eval` jobs via `experiments_queue` |
| `mysite-research-worker` | **Never** (Step 7 check 1, zero allowance stays zero for the worker) | Yes, via `ZoneGateway` | Per zone job (Step 7) | Trials, reports, `pysr_runs`, dossier files |
| `mysite-api` (`/research` router) | Never | Never | Owner view only | `dossier_decisions` only |

- The proposer is not a service: it is never started by `mysite-api`, the FreshnessSupervisor, `research_worker.py`,
  a PC scheduled task or a GitHub workflow (AST/text guard, S8-G1). It runs on the PC under the owner's account,
  exits when done, and holds no lake connection.
- **`Zone1LedgerView`** (in `api/data/trial_ledger.py`, `[STEP-6/7 SYNC]`): read-only views opened through
  `experiments_queue`: `zone1_trials(plan_id)` (ids, `ast_canonical`, `candidate_hash`, status, raw single-trial
  statistics), `all_ast_canonical(plan_id)` (every zone, strings only), `prescreen_results(plan_id)` (leaders and scores
  of completed `prescreen_runs`), `zone_plan(plan_id)` (boundaries only). It never selects from `validation_reports`,
  `zone3_*`, `dossiers`, `romano_wolf_reports` or non-`zone1` trial statistics (SQL-text guard plus a planted-canary
  test, S8-G3).
- The worker keeps zero network imports. Its transitive import graph never reaches `llm_discovery_client`,
  `api.data.attention.llm_client` or `httpx`, and a `sys.addaudithook` run of every job kind records no
  `socket.connect` (S8-G1).

### Provider and budget contract (settles D-41's `[ROADMAP CHECK §5.2–5.3, §8.3]`)

- **Settings:** a new owner file `api/data/llm_discovery.json` (never written by software; D-31), validated by
  `llm_discovery_client.load_settings()` into `llm_onboarding_settings.Settings` plus discovery fields: `mode ∈ {off,
  live}` (default `off`; a bad file ⇒ `off` plus a fixed-code error), `providers` (same `ProviderConfig` shape),
  `daily_call_budget` (default 20), `min_seconds_between_calls` (default 60), `prompt_char_cap` (default 15,000),
  `max_tokens` (default 2,000), `proposals_per_call` (≤ 5), `discovery_neuron_cap`. `openrouter.ai` anywhere in the
  file fails validation, and the existing guard also scans `api/data/*.json`.
- **Budget state:** `Budget(path=<SCREENER_DATA_ROOT>/research/state/discovery_budget.json)`, outside the checkout
  (overlay-location test extended). Narrative's `budget.json` is read, never written.
- **Cloudflare headroom rule (narrative can never be starved).** All Cloudflare calls of the account share
  `FREE_NEURONS_PER_DAY`. A discovery provider of kind `cloudflare` is allowed only if
  `discovery_neuron_cap ≤ FREE_NEURONS_PER_DAY − narrative.daily_neuron_cap − 500`, and each call is refused unless
  `discovery_spent_today + neuron_bound(call) ≤ discovery_neuron_cap`. The bound is computed before the send, not the
  reserve. Then narrative's own guard (spend + reserve ≤ 9,000) still holds, the account stays below 10,000, and
  narrative's 14-call reserve logic never sees a 429 caused by discovery. With today's 9,000 the headroom is 500
  neurons: one `gpt-oss-120b` call (bound `5,000·31,818/10⁶ + 2,000·68,182/10⁶ ≈ 295`), and no `qwen` call (its
  `max_tokens` 10,000 alone bounds at about 2,909). **Conclusion: iterative discovery does not fit the D-38 free plan.**
- **Recommended provider: Groq free plan.** It is already in `PROVIDER_HOSTS` and `KEY_ENV` (`GROQ_API_KEY`) and
  present but disabled in narrative's settings, so there is no new host, no new client code and no Cloudflare neurons.
  The defaults keep each request at or below 7K tokens (`prompt_char_cap` 15,000 at the client's 3 chars/token bound
  ≈ 5K, plus `max_tokens` 2,000), under the 8K TPM, with ≥ 60 s between sends. The daily total stays at or below
  `20 × 7K = 140K` tokens, under the 200K TPD (F10). If narrative later enables Groq, both share one Groq account; the
  discovery validator then requires `discovery.daily_call_budget + narrative.daily_call_budget ≤ 28` (≈ 200K / 7K).
  `[OWNER: open question 2: approve Groq for discovery (D-41 amendment), or accept the 1-call/day Cloudflare
  path, or approve another provider]`.
- **No fallback into Cloudflare by accident:** a discovery provider list may contain a `cloudflare` entry only when the
  headroom rule leaves at least one call's bound; otherwise validation fails. So a Groq 429 (which `llm_client` falls
  back on) can never spill into narrative's neurons.

### Hypothesis-to-AST protocol

1. **Context (Zone 1 only, deterministic, ≤ `prompt_char_cap`).** Built from `Zone1LedgerView`: the DSL grammar card
   (operators, windows, constants, caps, `LEAF_CALENDARS` classes), the plan's prescreen leaders (series id or
   `ast_canonical`, horizon, `|IC|`, ICIR, dCor, MI ranks, cluster ids), up to 60 most recent `zone1` trials with
   their raw Zone-1 statistics, and up to 120 most recent `ast_canonical` strings (any zone, strings only). Truncation
   order is fixed and logged; the context's `sha256` is stored. Zone-2/3 rows, `validation_reports`, DSR, PBO, RW
   p-values and dossier content never enter it.
2. **Answer schema** (strict, `additionalProperties: false`, parsed by `llm_client.parse_answer`):
   `{"proposals": [{"mechanism_statement": str ≤ 1,200, "counterparty": str ≤ 400, "falsification_criteria": str ≤
   600, "candidate_ast": object, "polarity": "mean_revert"|"momentum", "target_legs": [{"instrument": str, "weight":
   number}] (1–4), "hedge": "none"|"btc_beta"}] (1–`proposals_per_call`)}`. Field order puts the mechanism first.
3. **Mechanical checks, in order, per proposal** (no data read). A failure appends one `dsl_rejections` row with
   `initiator = 'llm_agent'` and its code, and the proposal goes no further:
   - Step 7 `dsl.parse` (grammar, caps, grids, types, calendars, root type, thresholds from the table);
   - **mechanism consistency**: the statement names every leaf by its `series_id` or registered `display_name`,
     otherwise `mechanism-inconsistent`;
   - legs: `Σ|w| = 1` within 1e-9, `normalize_instrument` succeeds, otherwise Step 5 codes;
   - Step 7 similarity `> 0.70` against every trial of the plan **and** earlier accepted proposals of the same call
     (`ast-too-similar`).
4. **Accept.** Append a `proposals` row (v5, before any job). Its fields are `proposal_id`, `plan_id`, `campaign_id`,
   `initiator`, provider, model, `context_sha256`, `response_sha256`, the mechanism, counterparty and falsification
   texts, `ast_canonical`, `ast_hash`, `candidate_hash`, `polarity`, `legs_json` and `created_utc`, hash-chained. Then
   enqueue one `zone1` `dsl_eval` job with `jobs.initiator = 'llm_agent'` and `jobs.proposal_id`. The worker copies
   `initiator` from the job row into `trials.initiator`, never from parameters.
5. **No code path:** the model's text is stored and shown as data. It is never parsed as code, a path, a URL or a
   command. Step 7 check 2 already bans `eval`/`exec`/`subprocess`/`git` in the research packages.

---

## (b) Optional offline symbolic regression — PySR in `--group discovery`

- **Packaging.** `api/pyproject.toml` gains `[dependency-groups] discovery = ["pysr==<stable>", "juliacall==<pin>"]`
  (exact pins, hash-locked in the universal `uv.lock`; shared packages keep the main lock's versions, as `xreader`
  does) `[PLAN VERIFY: PySR's requires_dist (numpy, pandas, sympy, scikit-learn, click, juliacall), Windows + Linux
  py3.12 resolution, no sdist builds]`. It is not a default group. CI's `uv sync --project api` and `mysite-api` never
  install or import it (lock-reachability test plus `import api.main` check). scikit-learn arrives only through this
  group; Step 7's "no sklearn" rule for `prescreen.py` stays.
- **Offline Julia.** `juliacall` downloads Julia and `SymbolicRegression.jl` at first import unless they are already
  provisioned. Provisioning is a separate owner step, `python -m api.scripts.discovery_setup`, run with network by
  the owner, never by the worker. It resolves the Julia project into `<SCREENER_DATA_ROOT>/research/julia/` and writes
  a manifest with hashes. A `pysr_search` job refuses to start (`julia-not-provisioned`) unless the manifest
  verifies and the worker environment sets `PYTHON_JULIAPKG_OFFLINE=yes` and `JULIA_PKG_OFFLINE=true` `[PLAN VERIFY:
  exact variable names for the pinned juliacall/juliapkg]`. Julia's own sockets bypass Python audit hooks, so
  offline mode plus the pre-provisioned depot is the control. An OS firewall rule for the worker is an owner option
  `[OWNER: open question 3]`.
- **Where it runs.** Job kind `pysr_search` in `mysite-research-worker`, **Zone 1 only**, accepted only when the
  worker starts with `--allow-pysr`. Julia threads ≤ `pysr.threads` (default 4); the worker exits after each PySR job
  so Julia's memory is released, and the service manager restarts it `[PLAN VERIFY: restart behaviour of the worker
  service]`. `deterministic=True`, `parallelism="serial"` and a fixed `random_state` make a run reproducible.
- **Search space mapped to the DSL.** Inputs: 3–6 columns from Step 7's `panel_dag`, each a DSL sub-expression of
  ≤ 3 nodes built from prescreen leaders (e.g. `rob_z(leaf, 90)`). Target: Zone-1 forward log return `R_h` from
  `outcome_frame`, standardised. Operators: binary `ratio` (a fixed Julia definition returning NaN when `|y| ≤ 1e-12`,
  identical to Step 7's null rule) and unary `clip1`, `clip2`, `clip3`. No `+ − × exp log`. `maxsize` is set so the
  composed AST (inputs expanded) has ≤ 7 nodes. Constants are disabled where PySR allows it, and any constant that
  remains must be on Step 7's grid. These fixed Julia operator definitions are constants in our module, never input.
- **Conversion.** Each Pareto-front expression → Step 7 AST (inputs expanded) → `dsl.parse` → similarity → canary
  coverage (it is a normal DSL AST) → `zone1` `dsl_eval` job with `initiator = 'pysr'` and default thresholds per root
  type. An off-grid constant is rejected (`off-grid`). With `--round-to-grid`, the nearest-grid expression is proposed
  as a **separate** candidate flagged `rounded_from_pysr`. It goes through every gate and its own trial; PySR's loss
  for the unrounded form is never reported for it.
- **Accounting.** `pysr_runs(seq, run_id UNIQUE, plan_id, job_id UNIQUE, inputs_sha256, panel_sha256, pysr_version,
  julia_manifest_sha256, seed, n_pareto, n_proposed, n_rejected, created_utc, prev_digest, digest)` (v5) is committed
  before any candidate is enqueued. Each enqueued candidate is a trial like any other. Pareto members that are not
  proposed are listed in the run's result file.

---

## (c) Multiple-testing accounting and promotion dossiers

### Prescreen runs in `N_eff` (C8)

`N_eff_z1 = K_onc_z1 + n_unknown_z1 + n_excluded_z1 + n_prescreen_runs_z1`, clamped to `[1, N_raw_z1 +
n_prescreen_runs_z1]`. Each completed `prescreen_runs` row of the plan counts as one unseen look: a feature
selection whose outcome is not a strategy return series. `pysr_runs` are not added, because every candidate they
produce is already a trial. Zone-2 and Zone-3 reports record `n_prescreen_runs_z1` in `n_eff_ref_json`. `[STEP-7
SYNC]`

### Romano–Wolf stepdown — `api/analytics/backtest/validation/romano_wolf.py` (worker only)

- **Families.** Zone 1: every `completed` `zone1` trial of the plan (all campaigns), on the common window (Step 6
  rule, `T ≥ 60`). Zone 2: every candidate with a `completed` `zone2` trial of the plan, on Zone-2 out-of-sample days.
  `n_unknown` trials (no returns) cannot enter the bootstrap. The report records them, and a family with
  `n_unknown / N_raw > 0.10` is marked `incomplete-family`, which fails the promotion gate.
- **Statistic.** `t_i = SR̂_i · √T` per trial, testing `H0_i: SR_i ≤ 0`.
- **Bootstrap.** Circular block bootstrap of the whole `T × N` return matrix, with the same block indices for every
  column so cross-strategy correlation is kept. Block length `⌈T^{1/3}⌉`, `B = 2,000`, seed fixed per report.
  Bootstrap statistics are re-centred on the observed `SR̂_i`.
- **Stepdown** (Romano–Wolf 2005). Order the statistics in descending order. At step `j`, `c_j` = the `(1 − α)`
  quantile of `max` over the not-yet-rejected set of the re-centred bootstrap statistics. Adjusted p-values come from
  the same max distributions, with monotonicity enforced (`p̃_(j) = max(p̃_(j−1), p_(j))`). `α` is reported at 0.05;
  the p-values themselves are stored.
- **Storage.** `romano_wolf_reports(seq, report_id UNIQUE, plan_id, zone, family_trial_ids_json, n_raw, n_unknown,
  common_days, method_json, results_json, incomplete_family, created_utc, prev_digest, digest)` (v5, written by the
  worker after the trials, never before). Job kind `rw_run`, enqueued by the dossier builder.
- **Budget.** `N ≤ 500`, `T ≤ 2,000`, `B = 2,000` in ≤ 2 min and ≤ 1 GB RSS (NumPy, chunked over `B`).

### Promotion dossiers

- **Build.** Job kind `dossier_build` (worker, deterministic) runs for **every** candidate with a completed `zone2`
  trial. Building for all of them, not only the good ones, means no selection is hidden. It reads the ledger and,
  through a Zone-2 gateway, `series_meta` only. It writes
  `<SCREENER_DATA_ROOT>/research/dossiers/<dossier_id>.dossier.json` with exclusive create (`open(…, "xb")`, then
  `fsync`; never overwritten, so no `os.replace`). It then appends `dossiers(seq, dossier_id UNIQUE, plan_id,
  candidate_hash, revision, prev_dossier_id, file_sha256, content_sha256, gate_json, created_utc, prev_digest,
  digest)`. The sections follow roadmap §5.4:
  1. mechanism, counterparty and falsification criteria (from `proposals`, or "owner-written" for human trials);
  2. causal availability and vintage audit: per leaf `vintage_class`, `LEAF_CALENDARS` class, carry limit, median
     knowledge lag (Step 1 metadata), and a refusal note if any input is `mutable_warning`;
  3. statistical proof pack: Zone-1 vs Zone-2 Rank IC/ICIR, CPCV path fan and walk-forward (Step 6/7), DSR with both
     `N_raw` and `N_eff_z1`, the Zone-1 PBO distribution, the Zone-2 RW adjusted p-value, price / funding / fee PnL
     split and breakeven slippage in bps (Step 5);
  4. parameter sensitivity plateau: every AST parameter moved one grid step down and up (all combinations, ≤ 27
     points). Each point is a `zone1` trial (file-drawer rule, counted in `N_eff_z1`) and is shown as a heatmap.
     Roadmap §5.4's ±20% maps to grid neighbours because off-grid values are not allowed;
  5. failure modes: the worst three drawdown episodes and the weakest volatility/liquidity regimes from Step 6 regime
     attribution on Zone-2 returns.
- **Gate (`gate_json`, computed, not a decision).** `DSR(N_eff_z1) ≥ 0.95`, Zone-1 `PBO ≤ 0.25` (roadmap §5.3),
  Zone-2 RW adjusted `p ≤ 0.05`, family not `incomplete-family`, no `mutable_warning` input.
- **Owner decisions** (`dossier_decisions(seq, decision_id UNIQUE, dossier_id, decision, note ≤ 2,000, decided_utc,
  prev_digest, digest)`), appended only through `POST /api/research/dossiers/{id}/decisions`. That route is
  `mysite-api`, single-owner over Tailscale (D-1), and sends `expected_last_digest` for optimistic concurrency.
  The state machine:
  - revision 1 (after Zone 2): `approve_zone3 | rejected | archived`. `approve_zone3` returns 409 `gate-not-met`
    unless every gate item passes.
  - `zone3_unlock` (Step 7 CLI + TTY) additionally requires an `approve_zone3` decision (C9). The page never unlocks.
  - after the `zone3_holdout` report, `dossier_build` appends revision 2 (`prev_dossier_id`, Zone-3 section added).
    The decision on revision 2 is `approved_for_paper | rejected | archived`.
  - every decision is final for its revision. A later change of mind is a new revision built by the worker, never an
    edit.
- **Effects of `approved_for_paper`:** it records a decision. Nothing reads it in Step 8; Steps 9–11 decide, under
  D-42 and their own owner approvals, how a paper sleeve may consume it. No research module or the research router
  imports `direction_store`, `api.analytics.direction.mutate`, any execution package, or names `history.sqlite3` /
  `exec_ledger` (AST/text guard, S8-G7).
- **Tamper detection.** `verify()` (Step 6) also re-hashes every dossier file against `file_sha256`. A missing or
  altered file raises `LedgerIntegrityError('dossier')`: dossier sections show `unavailable` and decisions return
  503 `ledger-integrity`. Files are preserved, never repaired.
- **Never in the repo:** `.gitignore` gains `**/dossiers/` and `*.dossier.json`; nothing matching them is tracked
  (approval-store pattern, F4).

### Schema 4 → 5 (`experiments_queue.ensure_schema`, sequential and idempotent; raise moves to `> 5`)

New tables `proposals`, `pysr_runs`, `romano_wolf_reports`, `dossiers` and `dossier_decisions` (append-only, triggers,
chains). Nullable columns: `jobs.initiator`, `jobs.proposal_id`; `dsl_rejections.initiator`. Step 7's NULL-omitting
digest rule covers them. Job kinds: `pysr_search`, `rw_run`, `dossier_build`. `SQLITE_CONNECT_ALLOWLIST` and
`DUCKDB_CONNECT_ALLOWLIST` unchanged. `[STEP-6/7 SYNC]`

---

## (d) `/research` router and page

### API (`api/routers/research.py`, `api/models/research.py`)

Registered in `PAGE_ROUTER_CONTRACTS` as `"research.py": {"domains": ("research_lake",), "health_files":
("models/research.py",)}`. Imports allowed: FastAPI, pydantic, `api.data.experiments_queue`, `api.data.trial_ledger`
(readers, `append_dossier_decision`), `api.analytics.chart_health`. Never imported: `catalog_store`, `zone_gateway`,
`llm_discovery_client`, `llm_client`, anything under `api.analytics.research` or `validation/`. No lake access, so
there is no M7 interaction.

| Method and path | Effect | Errors |
|---|---|---|
| `GET /api/research` | Worker heartbeat/toggle, zone plans (boundaries, seal start, shared seal), counts per zone, ledger `verify()` state, `chart_health`. | — |
| `GET /api/research/plans/{id}/prescreen` | Prescreen runs and cluster leaders (Zone 1). | 404 |
| `GET /api/research/plans/{id}/proposals` | Proposals with mechanism text, `ast_canonical` (pretty-printed tree), legs, status of their trial, and rejections with codes. | 404 |
| `GET /api/research/plans/{id}/ledger` | Audit view: every trial (all zones, all initiators), chain heads, `verify()` result, `N_raw`, `N_eff_z1` breakdown. | 404 |
| `GET /api/research/dossiers/{id}` | Dossier content (from the file, checked against `file_sha256`) plus its decisions. | 404; 503 `ledger-integrity` |
| `POST /api/research/dossiers/{id}/decisions` | `_json` body `{decision, note, expected_last_digest}`; appends one decision under the state machine. | 400; 409 `gate-not-met`, `invalid-transition`, `stale`; 503 `ledger-integrity` |

No route enqueues a proposer run, PySR, Zone-2, Zone-3 or RW job, and none unlocks Zone 3. No route ranks candidates by
a statistic: the default order is `created_utc`. Responses carry `ingest_cutoff`, `code_commit` and `candidate_hash`
and are headed "Hypothetical research result" (D-40).

### Page (`web/app/research/page.tsx`, `web/components/research/`)

- `ResearchWorkbench.tsx` mounts `<FreshnessStrip />`. The panels are `ZonePlanPanel`, `PrescreenTable`,
  `ProposalList` (mechanism first, then AST tree, legs, polarity as long / short wording), `LedgerAudit`,
  `DossierView` with `DossierDecision` (buttons only for transitions the state machine allows; the Zone-3 section
  says "Unlock at the PC terminal: `python -m api.scripts.zone3_unlock …`").
- Charts `CpcvFanChart.tsx`, `SensitivityHeatmapChart.tsx`, `DrawdownEpisodesChart.tsx`, `IcComparisonChart.tsx` each
  mount `<ChartStatus />`; `web/lib/api/research.ts`, `web/lib/types/research.ts`.
- Vocabulary: positive / neutral / negative, long / short, maker / taker; no `LABEL_PATTERN` word in source, so
  `test_perp_label_scope.py` is unchanged (C7). Model-written mechanism text is rendered as plain text, never as
  HTML or Markdown links.
- One nav entry in `web/components/shell/AppNav.tsx`; `/research` added to `web/e2e/route-inventory.ts`.

---

## (e) Governance sync, files, non-goals and the Hard Exit Gate

### D-41 / D-40 governance sync note (`governance-d39-d42-draft.md`, applied when D-41 is recorded)

| Tag in the draft | Resolution |
|---|---|
| D-41 `[ROADMAP CHECK §5.2–5.3, §8.3: whether iterative search fits the D-38 free-plan ceiling…]` | It does not (C2): about 500 neurons/day of headroom. Discovery uses Groq free (already allowlisted) or the 1-call Cloudflare path, per open question 2. |
| D-41 `[ROADMAP CHECK §5.2, §8.3]` (PySR) | Optional `--group discovery`, offline pre-provisioned Julia, worker-only, Zone 1, DSL-mapped operators ((b)). |
| D-41 `[ROADMAP CHECK §5.3]` (trial ledger) | Step 6 `experiments.sqlite3`; RW and prescreen accounting per (c). |
| D-41 `[ROADMAP CHECK]` sub-budget size | `discovery_neuron_cap ≤ 10,000 − narrative cap − 500`; Groq caps 20 calls/day, ≤ 7K tokens/request ((a)). |
| D-41 "Consequences: two provider-host homes" | Replace with: one host home (`llm_client.py`); `llm_discovery_client.py` is the one added importer (C1). |
| D-41 "Alternatives: paid provider (rejected: D-38)" | Unchanged; Groq free is not a paid provider, but it is a second provider use and needs the owner's amendment. |
| D-40 `[ROADMAP CHECK §4.3: route names and the workbench's scope]` | `/research` confirmed by roadmap §5.4 and this SPEC; `/workbench` stays tagged for Steps 3–4 (§4.3 is outside this SPEC's sources). |
| D-40 `[ROADMAP CHECK §3, §4.3: final transform list]` | Step 2 r3's feature-op registry plus Step 7's C1 additions is the transform list for research routes; the Quant Mode subset stays tagged for Step 4. |
| D-40 label allowance for `/backtest`, `/research` | Not needed; Steps 6 and 8 take none. |
| D-42 `[ROADMAP CHECK]` (§6 venues, sleeves, limits) | Out of scope (Steps 9–11); stays tagged. |

D-41 is recorded in `decisions.md` before Step 7 EXECUTE (owner answer 5, Step 7 r2.1) with this table applied. D-40
must be approved before Step 8 EXECUTE, because `/research` relies on it.

### Guards (new `api/tests/tooling_guards/test_research_discovery.py`, plus listed edits)

1. **Process boundary:** the worker's transitive imports (subprocess `import api.scripts.research_worker`) contain
   none of `api.data.research.llm_discovery_client`, `api.data.attention.llm_client`, `httpx`. An audit-hooked run of
   `dsl_eval`, `prescreen`, `pysr_search` (fixture Julia stub), `rw_run`, `dossier_build` and Step 7 zone jobs records
   no `socket.connect`. `llm_discovery_client.py` and `discover_propose.py` import none of `catalog_store`,
   `zone_gateway`, `duckdb`, `api.analytics.backtest.data`, `research_worker`. `discover_propose` is referenced by no
   router, supervisor job, worker, `deploy/` task or workflow.
2. **One sender, one added importer:** only today's importers (`api/data/attention/llm_onboarding_bot.py`,
   `llm_onboarding_validate.py`) plus `api/data/research/llm_discovery_client.py` import `api.data.attention.llm_client`. Step 7 check 1's research network set gains `api.data.attention.llm_client`
   with exactly that one allowance. `find_provider_host_leaks` is unchanged. `find_llm_subprocess_or_git` globs also
   `api/data/research/**` and `api/scripts/discover_propose.py`. `find_llm_tests_without_deny_network` globs also
   `api/tests/data/research/test_llm_discovery*.py`. The overlay-location test also covers the discovery state dir
   and the dossier and Julia dirs.
3. **Zone-1-only context:** SQL text in `Zone1LedgerView` touches only the allowed tables and zone values (AST + SQL
   string check). A planted canary string in Zone-2/3 rows, `validation_reports`, `romano_wolf_reports` and dossiers
   never appears in a built context.
4. **Discovery group isolation:** `pysr`/`juliacall` appear only under `[dependency-groups] discovery`; the default
   lock root does not reach them; `import api.main` and the default test run load neither.
5. **Dossier and decision isolation:** no research module or `research.py` imports `direction_store`,
   `api.analytics.direction.mutate`, an execution package, or contains `history.sqlite3` / `exec_ledger`. No
   `*.dossier.json` is tracked and the ignore lines are present.
6. **`/research` page rules:** covered by the unchanged `PAGE_ROUTER_CONTRACTS`, `freshness-coverage-guard.test.ts`
   and `test_perp_label_scope.py`.
Each check has a planted violation that fails red.

### Touched (Step 8)

New: `api/data/research/llm_discovery_client.py`; `api/scripts/{discover_propose,discovery_setup}.py`;
`api/analytics/research/{proposer_context,pysr_search,dossier}.py`;
`api/analytics/backtest/validation/romano_wolf.py`; `api/routers/research.py`; `api/models/research.py`;
`api/data/llm_discovery.json` (owner file, `mode: "off"`); `web/app/research/page.tsx`; `web/components/research/*`;
`web/lib/api/research.ts`; `web/lib/types/research.ts`; tests `api/tests/data/research/test_llm_discovery_client.py`,
`api/tests/analytics/research/test_{proposer_protocol,pysr_mapping,romano_wolf,dossier}.py`,
`api/tests/routers/test_research_router.py`, `api/tests/tooling_guards/test_research_discovery.py`,
`web/components/research/__tests__/*`.
Modified: `api/pyproject.toml` and `uv.lock` (`discovery` group); `api/data/experiments_queue.py` (v5, job kinds);
`api/data/trial_ledger.py` (`Zone1LedgerView`, new appenders, dossier file verify) `[STEP-6/7 SYNC]`;
`api/data/research/zone_gateway.py` is **not** touched; `api/scripts/research_worker.py` (`pysr_search`, `rw_run`,
`dossier_build`, `--allow-pysr`); `api/scripts/zone3_unlock.py` (C9) and the Zone-2 report's `N_eff_z1` (C8)
`[STEP-7 SYNC]`; `api/tests/tooling_guards/test_freshness_coverage_guards.py` (`PAGE_ROUTER_CONTRACTS` entry and the
three glob extensions in guard 2); `api/tests/tooling_guards/test_research_firewall.py` (check 1 set and allowance);
`.gitignore`; `web/components/shell/AppNav.tsx`; `web/e2e/route-inventory.ts`; `scripts/pc-sync/sync-main.ps1` only if
the owner opts in to `--group discovery` (open question 3).

### Strictly untouched

`api/data/attention/llm_client.py`, `llm_onboarding_settings.py`, `api/data/llm_onboarding.json` and every narrative
module; `PROVIDER_HOSTS`, `LLM_CLIENT`; `api/main.py` except the router include; every monitoring router, page and
component; `api/data/catalog_store.py`, lake writers and datasets; `zone_gateway.py`; `direction/history.sqlite3`
code paths; `SQLITE_CONNECT_ALLOWLIST`, `DUCKDB_CONNECT_ALLOWLIST`; `test_perp_label_scope.py`,
`test_approval_store_guard.py`, `test_import_boundary.py`; `deploy/**`; `.github/**`.

### Step 8 non-goals

Steps 3–4 (charting, Quant Mode, `/workbench`, shortcuts); Steps 9–11 (execution, allocator, NautilusTrader, paper
sleeves, anything that reads `approved_for_paper`); Telegram or any notification of proposals or dossiers; scheduled
or unattended proposer runs; any automatic promotion; new DSL operators (`+ − ×`) or sub-daily DSL; an LLM that sees
Zone-2/3 data or metrics; an LLM writing code, files or settings; a paid provider; a Zone-3 unlock from the web.

### Hard Exit Gate (all must pass; numbers are measured)

| Gate | Test | Pass condition |
|---|---|---|
| S8-G1 Process boundary | `test_research_discovery.py` | Guard 1 green with planted violations red. |
| S8-G2 Discovery client | `test_llm_discovery_client.py` (`deny_network` + `httpx.MockTransport`) | No real socket in any test; settings: bad file ⇒ `off`; `openrouter.ai` ⇒ invalid; a Cloudflare provider with `discovery_neuron_cap > 10,000 − narrative cap − 500` ⇒ invalid; with headroom 500 the second gpt-oss call of the day is refused before send (bound check); a Groq 429 never falls back to Cloudflare when Cloudflare is not listed; call counter increments before send; schema failure retried once; errors carry fixed codes and `redact()` removes planted key values; narrative's `budget.json` byte-identical after 100 discovery calls; guard 2 green. |
| S8-G3 Protocol | `test_proposer_protocol.py` | Context ≤ `prompt_char_cap`, deterministic (same ledger ⇒ same `context_sha256`); planted Zone-2/3 canaries absent; each rule (schema, grammar, caps, calendar, mechanism consistency, legs, similarity incl. within one answer) rejects with its code and one `dsl_rejections` row with `initiator = 'llm_agent'`; an accepted proposal has its `proposals` row before its job; the resulting trial has `initiator = 'llm_agent'` from the job column even when parameters claim otherwise. |
| S8-G4 PySR mapping | `test_pysr_mapping.py` (requires `--group discovery`; skipped with a visible reason in default CI, run on the PC gate) | Without the manifest or offline variables ⇒ `julia-not-provisioned`, no Julia start; two runs with the same seed give identical Pareto fronts; every converted AST evaluated by Step 2 ops equals PySR's own prediction on the panel within 1e-9 (NaN positions identical); converted ASTs pass the Step 1 canary; off-grid constants rejected, `--round-to-grid` creates a separate flagged candidate; `zone2` job refused; `pysr_runs` row before any enqueue; `import api.main` loads no `juliacall`. |
| S8-G5 Romano–Wolf | `test_romano_wolf.py` | 1,000 seeded families of `N = 20` strategies under the global null with pairwise correlation 0.5 and AR(1) 0.2 returns (`T = 750`): empirical FWER at `α = 0.05` in `[0.03, 0.07]`; with 3 planted true effects (SR 0.15/day) each is rejected in ≥ 80% of families; adjusted p-values monotone; equal to a slow reference implementation within 1e-12 on 5 fixtures; same seed ⇒ identical output; `incomplete-family` when `n_unknown / N_raw > 0.10`; `N = 500, T = 2,000, B = 2,000` ≤ 2 min, ≤ 1 GB. |
| S8-G6 `N_eff` with prescreen | `test_zone_validation.py` (Step 7 file, extended) | Step 7's 44-trial fixture plus 2 prescreen runs ⇒ `N_eff_z1 = 12`; `n_eff_ref_json` lists them. |
| S8-G7 Dossiers | `test_dossier.py` | A dossier is built for every Zone-2 candidate (none skipped); file written with exclusive create, a second write fails; flipping one byte of the file ⇒ `verify()` fails, dossier routes 503, decisions 503; triggers block `UPDATE`/`DELETE` on both tables; state machine: every invalid transition 409, `approve_zone3` with any gate item failing ⇒ 409 `gate-not-met`; `zone3_unlock` without `approve_zone3` refuses; sensitivity points are `zone1` trials counted in `N_eff_z1`; audit hook during build and decision opens no `history.sqlite3`, `exec_ledger` or `cache/` path; guard 5 green. |
| S8-G8 Schema | `test_experiments_queue.py` | `v0 → v5` … `v4 → v5` from either process, schema-identical to fresh v5, idempotent, racing-safe, `SchemaVersionError` on v6; a v4 ledger with 1,000 rows per table verifies unchanged after migration. |
| S8-G9 Router and page | `test_research_router.py`, `freshness-coverage-guard.test.ts`, `test_perp_label_scope.py`, web unit tests | Router registered and `chart_health` present; GET routes open no lake connection; the only POST is decisions; mechanism text is rendered as text (an injected `<script>` and `[x](javascript:…)` stay inert); `/research` mounts `<FreshnessStrip />`, the four charts mount `<ChartStatus />`; label scope lists unchanged and green. |
| S8-G10 No regression | full `api/tests/tooling_guards/`, Steps 1, 2, 5, 6, 7 suites, web tests | All green; narrative LLM tests unchanged and green; no monitoring router/page changed; allowlists unchanged; default `uv sync --project api` environment identical to before (package list diff empty). |

---

## Open questions (owner: j)

1. **One host home (C1).** Recommended: `llm_discovery_client.py` sends through `llm_client.py`, so the provider-host
   guard does not change and D-41's "named addition" becomes the importer allowance. Confirm, or keep the draft's
   second host home.
2. **Discovery provider (C2).** The Cloudflare free plan leaves about 500 neurons/day (one call) next to narrative's
   9,000. Recommended: approve Groq free (`openai/gpt-oss-120b`, ≤ 20 calls/day, ≤ 7K tokens per request) as a D-41
   amendment; alternatives: the 1-call/day Cloudflare path, or lower narrative's cap (not recommended).
3. **PySR on the PC.** Install `--group discovery` at all? If yes, `sync-main.ps1` must pass `--group xreader
   --group discovery`, the owner runs `discovery_setup` once with network, and optionally adds an OS firewall rule
   blocking the worker. Recommended: defer installing until the LLM loop has produced Zone-2 results; the spec and
   guards ship either way.
4. **Promotion gate thresholds.** Recommended: DSR ≥ 0.95, Zone-1 PBO ≤ 0.25 (roadmap §5.3), Zone-2 RW `p ≤ 0.05`,
   family unknown share ≤ 10%. Confirm.
