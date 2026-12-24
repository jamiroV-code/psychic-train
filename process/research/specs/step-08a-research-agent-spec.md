---
name: research:step-08a-research-agent-spec
description: "Step 8A SPEC: the autonomous research agent on top of Steps 7 and 8. A scheduled, budget-capped controller on the Linux laptop runs short research cycles (deterministic bandit planner, Zone-1 inspection jobs run by the network-free worker, a strategist call, mechanical gates, a critic on nominations only) and feeds Step 8's proposal protocol. The worker stays the frozen referee; the agent never sees Zone-2/3 results or third-party names; Zone-2 validations are owner-run, rationed and capped per plan with a Bonferroni gate item; a monthly zero-alpha placebo must admit nothing. Cheapest paid tier: Groq free for analysis, Claude Sonnet 5.5 and Opus 5.5 through the Batch API, under a hard local dollar cap (default 5 USD a month). Decision D-46 (approved 18-12-26). r1.2 applies the owner review of 16-12-26 (lineage rule, target-blind plan profile, pacing over 26 weeks, 2 cycles a day, Zone-2 B of 24,000 at M = 12 (r1.3), target-only placebo, base set B with UMask 0007)."
keywords: step 8a, research agent, autonomous discovery, controller, frozen referee, propose don't judge, bandit planner, thompson sampling, edge families, zone1_inspect, inspection recipes, n_eff, critic, nomination, zone 2 rationing, zone 2 budget, bonferroni, placebo, red team, motif memory, veto, playbook, llm_client, anthropic provider, batch api, groq, spend cap, usd budget, systemd timer, mysite-agent, d-46, d-41, d-38
date: 15-12-26
revision: r1.3 (18-12-26) — owner audit of r1.2 (PDF, 18-12-26) applied where it held, see Review log. r1.2 (16-12-26) — owner review r1.1 (3 CRITICAL, 4 HIGH, 1 MEDIUM) applied, see Review log. r1.1 (15-12-26) — independent review r1 (1 CRITICAL, 5 HIGH, 8 MEDIUM) applied, see Review log. r1 (15-12-26) first draft from the owner's research upload "Autonomous Quant AI Agent Design" (15-12-26) and owner direction "as cheap as possible, the only thing I pay for besides the server laptop, don't overdo it" (15-12-26).
status: VALIDATED-DRAFT r1.3.1 (validation 21-12-26 PASS); was DRAFT r1.3 (owner audit 18-12-26 applied; D-46 approved 18-12-26). No PLAN, no code. Depends on Steps 1 (r5), 2 (r3), 5 (r3), 6 (r2.2), 7 (r2.1), 8 (r2.1), D-40, D-41 and D-46 (approved 18-12-26). Lands after Step 8 merges; independent of Steps 9-11 and of Steps 3-4.
---

# Step 8A: autonomous research agent (controller on top of Steps 7 and 8)

**STATUS: VALIDATED-DRAFT r1.3.1 (validation 21-12-26 PASS; D-46 approved 18-12-26).** No PLAN, no code. Tags: `[STEP-n SYNC]` = must match that step's merged code;
`[PLAN VERIFY]` = a fact PLAN confirms before relying on it; `[OWNER]` = an owner decision this spec needs;
`[OPS SYNC]` = an addition to `ops-linux-laptop-server-spec.md`.

## Summary

Step 8 lets a model propose when the owner starts a run. Step 8A lets it propose **on its own schedule**, without
weakening anything Steps 6-8 built. The design rests on one rule from the 2025-2026 literature the owner's research
cites ("Propose, Don't Judge"): the part that learns and searches (the **controller**) is physically separate from the
part that judges (the **referee**), and the controller never sees a judgement it could adapt to.

- **Referee (unchanged).** `mysite-research-worker` (Step 1), the zone gateway (Step 7), the trial ledger, `N_eff`,
  CPCV, DSR, PBO (Step 6), Romano-Wolf and dossiers (Step 8). Network-free, deterministic, frozen.
- **Controller (new).** `mysite-research-agent`, a short-lived job started by a systemd timer on the Linux laptop. Each
  run advances a small persisted state machine: plan the next cycle, ask the worker for Zone-1 inspections, call a
  strategist model, run Step 8's mechanical checks, enqueue accepted proposals as `zone1` jobs, and, rarely, ask a
  critic model whether a Zone-1 survivor deserves one of the scarce Zone-2 slots. It has network (LLM hosts only) and
  never opens the lake. It reads Zone-1 results only, through Step 8's `Zone1LedgerView`.
- **Owner (unchanged authority).** Runs every Zone-2 validation and Zone-3 unlock from the terminal, decides every
  dossier, writes the playbook. Nothing the agent does reaches a monitoring page, the direction engine, a rule set or
  `mysite-exec`.

New statistical safeguards for a search that never stops: data-hygiene summaries of non-price series are computed once per plan at no
`N_eff` cost, and every inspection that touches a target or relates two series counts in `N_eff` like a prescreen
run; trial and inspection budgets are paced evenly over the plan's life (default 26 weeks); refined children of a
working rule compete inside their lineage, while different edges must stay below `|ρ| = 0.65`; Zone-2 nominations
are rationed (default 2 a week); each zone plan gets a fixed Zone-2 budget (default 12 validations, at most 25) and a
Bonferroni item `p ≤ 0.05 / 12`, on 24,000 bootstrap draws and validated in pre-committed rounds, joins the revision-1 dossier gate; a monthly
**zero-alpha placebo** campaign must admit no candidate.

Cost (owner, 15-12-26: as cheap as possible): analysis on **Groq free**; strategy on **Claude Sonnet 5.5** and
critique on **Claude Opus 5.5**, both through the **Message Batches API** (half price) with prompt caching; a **hard
local dollar cap** checked before every paid call (default 5 USD a month, 0.50 USD a day; at 2 cycles a day the worst
case, placebo included, is 4.34 USD a month and the expected spend about 2.5 to 3.1 USD). Setting the cap to 0 runs a reduced agent on Groq only.

What the owner's research proposes and this spec **does not** adopt, with reasons, is in section (k).

## Source hierarchy and conflicts resolved

Order: (1) `main` @ `b16dc3d` (15-12-26, narrative P0 merged); (2) `process/context/*`, `api/tests/tooling_guards/`;
(3) governance file (D-38 on main, D-40, D-41, D-46 below), Steps 1, 2, 5, 6, 7, 8 and the ops spec as synced
14-12-26 (specs tree `47edb56`); (4) the owner's research upload "Autonomous AI Edge Discovery and Uninterrupted
Live Execution" (15-12-26, "the research" below).

| # | The research says | Higher source says | Spec follows |
|---|---|---|---|
| A1 | 24/7 daemon with ~15 cycles a day, ~205 USD a month on GPT-6.3/6.2, Claude Fable 5.2 and GPT-6 Luna. | Owner 15-12-26: as cheap as possible, the only paid item besides the laptop. Standing rule until then: 0 USD. | Groq free + Sonnet 5.5 / Opus 5.5 on Batch, hard cap 5 USD a month by default (section (g)). Provider choice is an owner file; no OpenAI or Google provider in r1. |
| A2 | Tools exposed through a first-party stateless MCP server. | Step 8: one provider-host home, no new sockets in research code; the agent runs in-process. | Typed Pydantic tools called in-process; no MCP server, no listening socket. Tool schemas are hashed and logged, so an MCP front can be added later without changing the tools (k). |
| A3 | Analyst runs "deep Zone-1 MCP queries" on the lake (distributions, regime splits, cointegration). | Step 8: nothing that talks to a network reads the lake. | Inspections are worker jobs (`zone1_inspect`, closed recipe list); the agent reads their results from the ledger. Each run counts in `N_eff` (section (c)). |
| A4 | Critic picks candidates and submits Zone-2 validation (max 2-3 a week). | Step 7: Zone-2 runs only from the owner CLI `zone_plan.py validate` (TTY). | The agent **nominates**; the owner runs `validate`. Rationing is enforced at nomination (section (e)). |
| A5 | Owner rejection tags ("rejected: funding-drag") feed the critic immediately. | Step 8 / "Propose, Don't Judge": the controller must not see validation outcomes. A dossier decision is a Zone-2 outcome. | Owner tags never reach the agent within the plan they came from. The owner may fold lessons into the playbook only when a new zone plan starts (section (h)). |
| A6 | Semantic mechanism diversity via paid embeddings. | Cost rule; Step 7 already has leaf-grounded AST similarity. | A closed `mechanism_family` enum on every proposal plus bandit quotas; Zone-1 return correlation ≤ 0.65 against other lineages and nominated trials (section (d)). No embeddings. |
| A7 | e-LOND online e-values. | Step 8 gates use p-values (Romano-Wolf, `B = 2,000`). Converting Zone-2 results to e-values is not specified anywhere; reshaped LOND falls below the bootstrap p floor after a few validations. | A fixed Zone-2 budget per plan with a Bonferroni gate item, valid under any dependence (section (f)). |
| A8 | Hourly EMAs, intraday seasonality, wallet order-flow, PEAD, liquidation cascades. | Step 7 DSL is daily-only (Step 8 non-goal: sub-daily DSL); the lake holds no wallet, earnings or liquidation data. | Families needing missing data or sub-daily DSL are `blocked` in the family registry; the agent never asks for a collector (section (d)). |
| A9 | Six-phase rollout ending in micro-live trading. | D-42: execution is BTC and ETH, long-only, through Steps 9-11 and their own approvals. | Step 8A ends at dossiers. A dossier on another instrument stays research until a new owner decision (section (k)). |
| A10 | Telegram alerts from the agent. | Step 8 non-goal: no notification; Telegram keys live with the narrative bot. | The agent writes digest rows; a supervisor job in `mysite-api` sends one daily digest through `telegram_notifier.py` (section (i)). The agent holds no Telegram key. |

## Facts on `main` that shape Step 8A (checked 15-12-26 against `b16dc3d`)

| # | Fact | Consequence |
|---|---|---|
| F1 | `api/data/attention/llm_client.py`: `PROVIDER_HOSTS = ("api.cloudflare.com", "api.groq.com")` (:42), `DEFAULT_RESERVE = 1600.0` (:47), `class Budget` (:118) counts calls and Cloudflare neurons, no dollars. Importers outside tests: `llm_onboarding_bot.py`, `llm_onboarding_validate.py`. | Adding Anthropic means one more host in `PROVIDER_HOSTS` (the fourth, after R4a's Gemini) and a dollar meter (section (g)). Step 8 adds `llm_discovery_client.py` as the one extra importer; Step 8A adds none (it calls through `llm_discovery_client`). |
| F2 | `api/data/telegram_notifier.py`: `httpx`, redirects off, redacted, Brussels quiet hours 23-07, daily digest; no-ops without `TELEGRAM_BOT_TOKEN`/`TELEGRAM_CHAT_ID`. | The digest goes through it from `mysite-api` (A10). |
| F3 | Narrative P0 (PR #297, `b16dc3d`) adds `api/tests/tooling_guards/test_p0_guards.py`; `test_frozen_allowlists_did_not_grow` pinned `len(SQLITE_CONNECT_ALLOWLIST) == 6` (7 on main since PR #339) and `len(DUCKDB_CONNECT_ALLOWLIST) == 2`. P0 adds no LLM call and no provider host. | Step 8A adds **no** SQLite or DuckDB opener (all agent tables live in `experiments.sqlite3` through `experiments_queue.py`, spend state in a JSON file). Steps 1, 9 and Step O phase O-1 do add openers: their PLANs raise these pinned counts in the same change (handover section 6). |
| F4 | Groq rate-limit page (read 15-12-26): `openai/gpt-oss-120b` and `qwen/qwen3.8-27b` at 10 RPM, 100 RPD, 8K TPM, 200K TPD, stated as Developer-plan base limits; free-plan limits are only on the account page. Step 8 F12 (09-12-26) had recorded 30 RPM, 1K RPD. | The agent has its own Groq quota (≤ 12 calls a day) and every call stays within ≤ 9,000 characters in and 2,500 completion tokens (reasoning included, section (g)), under 8K tokens a minute; inspection results reach the analyst only as ≤ 2.5 KB projections (section (c)). Rechecked 18-12-26: same figures, still labelled Developer-plan base limits, no change note `[PLAN VERIFY: the account's own free-plan limits page]`. |
| F5 | Anthropic first-party prices (Claude API skill table, cached 03-11-26): Haiku 5.5 0.10 / 0.50 USD per million input / output tokens (≤ 100K prompt), Sonnet 5.5 2 / 10, Opus 5.5 4 / 20, Fable 5.2 8 / 40; Message Batches at 50 %. Sonnet 5.5 cache reads 0.10, Opus 5.5 cache reads 0.20. | Cost model in (g) `[PLAN VERIFY: live pricing page; whether batch and cache discounts stack]`. On Sonnet 5.5 and Opus 5.5 `budget_tokens` returns 400 and thinking cannot be disabled: `max_tokens` bounds thinking plus answer, effort sets depth (section (g)). |
| F7 | `api/data/dataset_registry.py` (`DatasetSpec`: `dataset_id`, `domain`, `provider`, …) has no venue or metric field. Step 1's `series_id` grammar is `{family}:{source_id}:{instrument}:{interval}:{field}` with instrument `[A-Za-z0-9._-]+`. | The alias table takes `source` and `field` from the Step 1 grammar's code-owned registry (R3). |
| F8 | Step 7 `compile_backtest(ast, *, campaign, legs, polarity, …)` takes the legs from the campaign; the DSL AST is one signal. | `pairs_cointegration` exists only in owner-defined 2-leg campaigns (section (d)). |
| F6 | Ops spec r2.2: one laptop runs production, research and exec; slices `prod-core`, `research-batch` (worker, backup), `exec-isolated`; `discovery.env` holds `GROQ_API_KEY` for the Step 8 CLI; `mysite-research-worker` has no network and no keys. | New unit under `research-batch.slice` with its own user and env file `[OPS SYNC]` (section (i)). |

---

## (a) Roles, processes and the information boundary

| Role | Process | Network | Lake | Sees | Writes |
|---|---|---|---|---|---|
| Controller | `mysite-research-agent` (timer, short-lived, Linux user `mysite-agent`) | LLM hosts only, via `llm_client` | **Never** | `Zone1LedgerView` (Step 8) + plan profile + inspection results + playbook + family registry | agent tables, `proposals`, `dsl_rejections`, `zone1` jobs (`dsl_eval`, `zone1_inspect`, `zone1_profile`), `nominations` |
| Analyst (model) | inside the controller | Groq | Never | Zone-1 inspection results and the cycle brief | nothing directly (its output is parsed) |
| Strategist (model) | inside the controller | Anthropic Batch (or Groq when the cap is 0) | Never | evidence sheet, motif statistics, playbook, DSL card, campaign contract | nothing directly |
| Critic (model) | inside the controller, nominations only | Anthropic Batch | Never | one candidate's proposal and its Zone-1 statistics | nothing directly |
| Referee | `mysite-research-worker` | **Never** | Yes, through `ZoneGateway` | its job | trials, inspection results, reports, dossiers |
| Owner | terminal and `/research` | — | — | everything | zone plans, Zone-2 runs, Zone-3 unlocks, dossier decisions, playbook, settings |

Rules:
- **R1.** The controller imports none of `catalog_store`, `zone_gateway`, `duckdb`, `api.analytics.backtest.data`,
  `research_worker` (Step 8 guard 1, extended to `api/research_agent/**`).
- **R2.** The controller reads only through `Zone1LedgerView`, extended with `inspection_results(plan_id)`, `plan_profile(plan_id)`,
  `agent_state(plan_id)` and `zone1_ast_canonical(plan_id)` (Zone-1 strings only; the similarity gate still compares
  against every zone in code and returns only its code) `[STEP-8 SYNC: guard 3's allowed-table list gains the agent
  tables]`. It never selects from `validation_reports`, `romano_wolf_reports`, `zone3_*`, `dossiers`,
  `dossier_decisions` or non-`zone1` trial statistics (Step 8 S8-G3 canaries, extended).
- **R3.** Models never see a name that a third party controls. Each prompt references series by **alias**
  (`s001`, `s002`, ...; `^s[0-9]{3,5}$`) from a per-plan alias table `{alias: family, source, instrument, interval, field, unit}` built
  from the plan's metadata snapshot. `family`, `source`, `interval` and `field` are the components of the Step 1
  `series_id` grammar (`{family}:{source_id}:{instrument}:{interval}:{field}`), and each must be a member of the
  code-owned Step 1 registry (closed enums in code, never read from a feed): `source` tells Hyperliquid perp from
  Binance spot, `field` is the metric key. (`api/data/dataset_registry.py` on `main` has no venue or metric field, so
  the Step 1 grammar is the source of these enums `[STEP-1 SYNC]`.) `instrument` is the Step 1 normalized form
  re-checked against `^[A-Za-z0-9._-]{1,24}$`, so HIP-3 names (`xyz.AAPL`, momentum spec §4.1), `BRK.B` and FRED codes
  (`WALCL`) pass; anything else ⇒ the series is left out of the agent's table. A 24-character token from that
  alphabet cannot carry an instruction of any length. `series_id`, `display_name`
  and any feed text (narrative titles, coin names, headlines) never enter a prompt. The model answers with aliases;
  the controller maps them back. This closes the indirect prompt-injection path the research warns about.
  `[STEP-8 SYNC: for `initiator = 'research_agent'` the mechanism check matches aliases, not display names]`
- **R3b.** Model text never flows into another model's prompt: the analyst's evidence sheet is structured numbers and
  enums only (no free-text field), and the critic sees the strategist's proposal fields, which are length-capped and
  shown to the critic as quoted data.
- **R4.** Model output is data. It is parsed against strict schemas and never executed, evaluated, used as a path,
  URL, SQL or command (Step 8 item 5). No `eval`, `exec`, `subprocess`, shell or file tool exists in the agent.
- **R5.** No route, supervisor job or worker job starts the agent; only its systemd timer does (and the owner, by
  hand, `python -m api.research_agent run --once`). The hand-run entry points (`run --once`, `resume`, `placebo`) call
  `cache.require_single_root()` first (main #336, 21-12-26) and join the list in `test_cache_split_roots.py`.

## (b) The cycle state machine (`api/research_agent/cycle.py`)

A **cycle** produces at most `proposals_per_cycle` (default 1, maximum 2) proposals for one campaign. Because Batch
answers can take up to 24 hours, a cycle is a persisted state machine. The timer fires every 30 minutes; each run
advances **every** open cycle through **all** transitions that are ready and do not wait on someone else (a worker
job, a Batch answer, a trial), then exits. A run never starts a paid send after `run_wall_seconds` (default 240) and
the unit stops it at `RuntimeMaxSec=300`; an interrupted run leaves every cycle in its last committed state.

States (append-only `agent_cycles` rows, one row per transition, hash-chained like Step 6 tables):

1. `planned`: the planner picked `(plan_id, campaign_id, mechanism_family, mode)` (section (d)); `mode ∈ {new,
   mutate, crossover}` with parent trial ids for the last two.
2. `inspecting`: up to `inspections_per_cycle` (default 1, maximum 2) `zone1_inspect` jobs enqueued (section (c));
   a `mutate` cycle normally needs none and goes straight on.
3. `analysing`: inspections complete; one analyst call (Groq, synchronous) turns the compact projections of their
   results and of the plan profile (section (c)) into an **evidence sheet** (strict schema: up to 8 findings, each
   `{alias, recipe, statistic, value, horizon_days, direction ∈ {+, −, 0}}`). A finding that cites a series or recipe
   not in the inputs is dropped (`evidence-unsupported`).
4. `drafting`: the strategist request is prepared. To share one Batch and its cached prefix, a drafting cycle waits
   until every cycle started the same day is in `drafting` or `batch_gather_minutes` (default 90) have passed; then
   one run submits all waiting requests as one Batch (synchronous Groq at cap 0).
5. `checking`: answer parsed (section (d), wire format); each proposal runs Step 8's mechanical checks in order, then
   the 8A checks of section (d). Rejections append `dsl_rejections` with `initiator = 'research_agent'`, a new value
   distinct from Step 8's owner-run `llm_agent` `[STEP-8 SYNC]`.
6. `enqueued`: accepted proposals get their `proposals` row and one `zone1` `dsl_eval` job each (Step 8 step 4,
   `jobs.initiator = 'research_agent'`, plus `jobs.cycle_id`).
7. `awaiting_trials`: waits until every enqueued trial is `completed`, `failed` or `excluded` (or 48 hours).
8. `closed` (`completed | expired | failed`): `expired` when a Batch answer did not arrive within 26 hours;
   `failed` with a fixed code. Closing updates the bandit, lineage and motif statistics from the completed Zone-1
   trials.

**Start and pace.** All of a day's cycles start together in the first run after 07:00 Europe/Brussels, so
`open_cycles_max = cycles_per_day` (default 2, maximum 4). A cycle starts only if the plan's weekly allowances
(section (c), pacing) still hold room for it. `cycles_per_day` is a ceiling, not a target.

**Failures.** Three consecutive `failed` cycles, or any `ledger-integrity`, set `paused` (owner clears it with
`python -m api.research_agent resume`). Two codes do **not** count toward the three: `output-truncated` (the answer
stopped at `max_tokens`) and `model-refusal` (`stop_reason = refusal`). Neither is retried automatically (a retry
would spend again for the same likely result); both close the cycle `failed` with their code, and three of either in
7 days put a warning in the digest so the owner can raise `max_tokens` or read the prompts. A provider answer that the
account has no credit left (HTTP 400 "credit balance is too low") sets `paused(provider-balance-empty)` at once, with
no retry and no failure count. A kill switch is the owner file's `mode: off` (read at the start of every run).

**Shadow mode** (`mode: shadow`, used for the AG-G7 soak). Cycles run the full state machine, including
`zone1_inspect` and `dsl_eval` jobs, against the **synthetic placebo panel** (section (l)) in its own ledger
`state/research/experiments_shadow.sqlite3` (opened by `experiments_queue.py`, F3). Shadow never touches the real
lake, the real ledger, the real `N_eff` or real allowances, and nothing from it carries over to `live` (no bandit,
lineage or motif state). Spend is real and counted. Considered and rejected: shadow cycles that run real Zone-1
inspections without counting them. Those would be uncounted looks at the real Zone 1.

## (c) Zone-1 inspections, the plan profile and pacing

The agent's "deep data access" happens inside the referee, as data, with every look at a target counted.

**Plan profile (data hygiene only, once per plan, 0 `N_eff`).** At the plan's first agent cycle the agent enqueues one
`zone1_profile` worker job. It computes, over Zone 1 only and from the plan's series-metadata snapshot (Step 8 C10),
**unconditional** statistics of the series that can carry no information about a target:

| Part | Series | Content |
|---|---|---|
| `missingness` | every series, legs included | count, first and last day, share missing, longest gap |
| `hygiene` | every **non-price** series not excluded below | median, MAD, share of zeros, lag-1 and lag-7 autocorrelation of its own changes |

Excluded from `hygiene` (missingness only): every price family (`ohlcv:*`, `perp:*` prices, ETF and equity bars),
because any price series can be a near-twin of a leg (two venues' BTC perps correlate about 0.9999 a day, ETH and BTC
about 0.9 in stress); every series whose `instrument` equals a leg's instrument, whatever its family or source (a
leg's own funding included); and every split by regime, because Step 6's regime axes (BTC trend, BTC volatility
ratio) are built from the target. No part relates one series to another, to a regime or to a target, so the profile
adds **nothing** to `N_eff`. It is stored once (`jobs.result_json`, ≤ 2 MB), its `sha256` is pinned on the plan, and
a later campaign whose legs differ gets its own profile job (same rules).

**Counted inspections (`zone1_inspect`).** Everything else, including any moment of a price series and any regime
split:

| Recipe | Input | Output (stored in `jobs.result_json`) |
|---|---|---|
| `rank_ic` | 1 feature (registered op on 1 series), campaign target | Spearman IC and ICIR at 1/3/7/14/30 days (Step 6 diagnostics) |
| `regime_split` | 1 series (a leg's returns included), regime axis (Step 6 axes) | per-regime count, mean, std |
| `distribution` | 1 price series, a leg's returns or a leg's funding | quantiles, mean, std, skew, kurtosis, by year; for funding also persistence (AR(1)) and sign share |
| `dependence` | 2 series | Spearman, distance correlation, KSG MI (Step 7 prescreen primitives) |
| `lead_lag` | 2 series | pre-whitened CCF at lags −10..10 days (Step 2 op) |
| `cointegration` | 2 price series | Engle-Granger statistic and half-life (Step 2 `kalman_beta` residual) `[STEP-2 SYNC: residual stationarity test; add ADF if absent]` |

- **Accounting.** A completed `zone1_inspect` run counts as **one unseen look** in `N_eff_z1`, exactly like a Step 7
  prescreen run: `N_eff_z1 = K_onc + n_unknown + n_excluded + n_prescreen_runs + n_inspect_runs`, clamped to
  `[1, N_raw_z1 + n_prescreen_runs + n_inspect_runs]` `[STEP-7/8 SYNC]`. Reports record `n_inspect_runs_z1` in
  `n_eff_ref_json`. Pairwise recipes between two non-target series count too: they steer the search, and counting
  them is the conservative choice.
- **Caps.** `inspections_per_cycle` default 1, maximum 2; `inspections_per_plan` default 150, maximum 300; results
  ≤ 64 KB each in the ledger; cached by `(recipe, args_sha256, plan_id)`, so a repeat is served from the ledger and
  **not** counted again. The digest shows the current DSR hurdle so the owner sees the cost of each look.
- **Compact projection (what a model sees).** A deterministic function per recipe (`prompts.project_*`, code, no
  model) reduces each result and the plan profile to a fixed-field summary of ≤ 2.5 KB: top-k rows by a fixed key,
  values rounded to 3 significant digits, no free text. The analyst prompt is built from these projections and must
  fit Step 8's Groq client caps (prompt ≤ 9,000 characters, ≤ 2,500 completion tokens), which keeps a call far below
  Groq's 8K tokens a minute (F4); lowest-priority items are dropped first, and the drop is logged.
- **Never** a recipe on a Zone-2 or Zone-3 day: the gateway is opened with `zone='zone1'` (Step 7), and each result
  stores `max(event_ts)` < `z1_end` (checked).

**Pacing over the plan's life.** A zone plan lasts months (new plans need new history), so the agent spreads its
budgets evenly instead of spending them in the first weeks. `plan_horizon_weeks` (owner file, default 26, 8 to 52).
Each Monday 00:00 UTC, with `w = max(1, plan_horizon_weeks − weeks since the plan's first agent cycle)`:
`trial_allowance = floor((agent_trials_per_plan − agent trials so far) / w)` and
`inspection_allowance = floor((inspections_per_plan − inspections so far) / w)`. Unused allowance rolls forward by
construction. At the defaults (2 cycles a day, 1 proposal, 1 inspection on `new` and `crossover` cycles) the agent
uses about 13 trials and 6 inspections a week, so both caps last the 26 weeks. A cycle whose week has no inspection
allowance left runs on the plan profile and cached results; one whose week has no trial allowance does not start.
When all `M` Zone-2 slots of the plan are used (section (f)), the agent stops proposing in that plan: a Zone-1
survivor could no longer be validated.

## (d) Planner, families, lineages and memory (`api/research_agent/planner.py`, `memory.py`)

**Family registry** (`api/research_agent/families.py`, code, versioned): a closed enum of mechanism families from the
research's evidence table, each with required leaf kinds and an `executable_under_d42` flag. Availability is
computed per zone plan from its series-metadata snapshot (Step 8 C10); a family whose leaves are absent is
`blocked-missing-data`.

| Family | Tier prior | Needs | Today |
|---|---|---|---|
| `ts_momentum_crypto` | 1 | daily perp/spot bars | available once Step 1 / MF-1b land |
| `funding_carry` | 1 | funding; OI optional | funding available once MF-1b lands; OI leaves need a `LEAF_CALENDARS` entry `[STEP-7 SYNC]` |
| `vol_managed_momentum_equities` | 1 | equities daily bars | `[PLAN VERIFY: equities bars in the lake]` |
| `deleveraging_rebound` | 2 | OI, funding | blocked until OI is in `LEAF_CALENDARS` `[STEP-7 SYNC]`; no liquidation series |
| `cross_asset_lead_lag` | 2 | ALFRED/ETF/equities + crypto | available once Step 1 lands |
| `regime_conditioned` | 2 | any + `if_regime` | available |
| `pairs_cointegration` | 2 | a campaign with 2 legs, `btc_beta` hedge | only in a campaign the owner defined with 2 legs: Step 7's `compile_backtest(ast, *, campaign, legs, …)` takes the legs from the campaign, not from the AST, so the agent cannot create a pair `[STEP-7 SYNC / PLAN VERIFY: a 2-leg Step 5 basket campaign with one DSL signal; otherwise a pre-built spread series]` |
| `conditioning_filter` | 3 | narrative, on-chain, attention | **filter only**: these leaves may appear only inside `if_regime` conditions, never on the signal path (`tier3-root-leaf`) |
| `wallet_order_flow`, `pead_equities`, `intraday_seasonality`, `short_horizon_reversion` | — | missing data or sub-daily DSL | `blocked` (never planned) |
| `xs_momentum_crypto` | — | a cross-sectional operator the DSL lacks | not an agent family: the momentum spec's pre-registered campaign and MF-7b own it |

**Planner.** Deterministic Thompson sampling (seed = `sha256(plan_id, cycle_seq)`) over available families. Prior
`Beta(a0, b0)` per family from its tier (tier 1: 3/7, tier 2: 2/8, tier 3: 1/9); quotas over a rolling 50 cycles:
tier 1 ≥ 50 %, tier 2 ≥ 25 %, tier 3 ≤ 10 %, and every available family ≥ 1 cycle per 7 days (anti path-collapse).
The family posterior is updated **once per lineage**, not once per trial: a lineage counts as one success when any
of its trials is a success, so a dozen correlated children of one lucky rule cannot starve the other families. A
**success** is a completed Zone-1 trial whose own raw statistic, read from `Zone1LedgerView.zone1_trials`, clears a
fixed screen: net-of-cost (Step 5 headline cell) daily Sharpe t-statistic `SR̂ · √T ≥ 2.0`, not `ruined`, and not
`correlated` (below). DSR and PBO are never used by the planner or for ranking (Step 6: they are confidence
statements, never an objective). The screen is a search heuristic, never a gate.

**Lineages.** Every agent trial has a `lineage_id`. A `new` trial starts a lineage (its own trial id). A `mutate`
child joins its parent's lineage. A `crossover` child is assigned, when its Zone-1 trial completes, to the lineage of
the parent its daily returns correlate with most (the worker computes both); at proposal time `lineage-cap` is
checked against both parents' lineages. `lineage_trials_max` (default 12) caps the trials of one lineage, so the agent cannot hill-climb one
edge on Zone 1 for the rest of the plan. Every trial stays in the ledger and counts in ONC `N_eff_z1`, which already
discounts correlated siblings.

**8A proposal checks** (after Step 8's checks, each with a code and a `dsl_rejections` row):
- `family-missing` / `family-blocked`: `mechanism_family` absent from the enum or not available in this plan;
- `tier3-root-leaf`: a `conditioning_filter` leaf outside an `if_regime` condition;
- `counterparty-missing`: `counterparty` names no participant type from a short closed list (forced seller,
  liquidated leverage, hedger, index or rebalance flow, slow-information holder, liquidity taker, carry payer) plus
  free text;
- `cost-profile-missing`: `cost_and_horizon` lacks holding days, expected turnover per month, maker/taker intent or
  funding sign;
- `lineage-cap`: the lineage already holds `lineage_trials_max` trials;
- `plan-trial-cap`: the plan already holds `agent_trials_per_plan` (default 350) `research_agent` trials, or the
  week's trial allowance (section (c)) is spent. The agent then stops proposing, so the Zone-1 Romano-Wolf family
  stays within Step 8's `N ≤ 500` budget together with owner trials `[STEP-8 SYNC]`.

**Correlation mark (`too-correlated`).** After a Zone-1 trial completes, the worker appends an
`agent_trial_marks(trial_id, lineage_id, correlated, rho_max, rho_against)` row (chained). The trial is `correlated`
when its Zone-1 daily returns have `|ρ| > 0.65` with any trial in the comparison set:
- every success of **other** lineages of the plan, and
- every **nominated** trial of the plan, its own lineage included (the same edge never takes two Zone-2 slots).

Its own lineage's un-nominated ancestors and siblings are **not** in the set: a refined child of a working rule is
expected to correlate 0.75 to 0.90 with its parent. A crossover child is compared with **both** parents' lineages
under these rules after its assignment, so wrapping a nominated rule from another lineage in a light filter is caught.
Step 7's AST similarity gate (> 0.70) does not catch algebraic rewrites (`rob_z` for `pct_rank`, `delta` for a ratio
to an EMA can give return correlations near 0.9 at AST similarity below 0.7); this return-correlation mark is the
check that does. A `correlated` trial stays a trial (it counts) but is not a bandit
success and cannot be nominated.

**Lineage candidate.** Each lineage has at most one active nomination candidate: its non-correlated success with the
highest Zone-1 net t-statistic. A child that beats its parent supersedes it as the candidate; the parent stays a
trial and a success for the bandit, but is no longer offered for nomination. Once a lineage's candidate is nominated,
later children of that lineage that correlate with it are `correlated` (rule above).

**Motif memory** (AlphaMemo-style, derived and recomputable, not chained): `agent_motifs(plan_id, family,
edit_motif, n, n_success, n_rejected_by_code)`, where `edit_motif` is the canonical diff between a child AST and its
parent (operator swapped, window changed, leaf swapped, condition added); `n_success` counts children that are
successes under the lineage rule above. A motif with `n ≥ 8` and `n_success = 0` is **vetoed** for the rest of the
plan (the planner never proposes it again; asymmetric: a successful motif is only a soft prior). Built from Zone-1
outcomes only.

**Mutation and crossover** (`mode`): parents are Zone-1 successes of the plan; the strategist is told the parent
ASTs and which node to change. The child still passes Step 7's similarity gate (> 0.70 rejected), so small tweaks
of a parent cannot multiply.

**Strategist wire format.** Anthropic strict structured outputs reject recursive schemas, so the answer is flat
JSON (requested through `output_config.format`, since forced `tool_choice` returns 400 on Sonnet 5.5 and Opus 5.5):
`{proposals: [{mechanism_family, mode, parent_trial_ids, hypothesis ≤ 600, counterparty: {type, text ≤ 200},
cost_and_horizon: {...}, polarity, nodes, root}]}`. `nodes` is a list of at most 7 flat objects
`{op, alias, inputs, params}`: `op` is Step 7's operator enum plus `leaf`; a `leaf` node has `alias` (pattern
`^s[0-9]{3,5}$`, matching the per-plan alias table, which may exceed 999 series) and no inputs; an operator node has `inputs` = indices of earlier nodes only (so the list is a DAG in
topological order, with no recursion) and `params` = numbers; `root` is the index of the output node. The controller
turns the list into Step 7 DSL text and Step 7's own parser and compiler validate it (arity, ≤ 7 nodes, ≤ 3 params,
leaf calendars); any failure is a Step 8 mechanical rejection. A prompt lists at most 150 aliases: those of the
planned family's leaf kinds, ranked by the plan profile's coverage, plus the parents' leaves. Schema limits that
strict decoding does not enforce (numeric ranges, string lengths, item counts above 1) are checked in Python after
parsing. No schema field asks for free-form reasoning (a field like "step-by-step reasoning" invites long answers
and refusals); `hypothesis` is a short mechanism statement. `[STEP-7 SYNC: operator enum; PLAN VERIFY: strict-mode
limits on enums and nullable fields, and structured outputs inside a Batch request]`

## (e) Nominations: rationing the Zone-2 slots

- Each lineage's active candidate (section (d)) is a **nomination candidate**. Each week (Monday 00:00 UTC) the
  agent ranks candidates by their Zone-1 t-statistic and sends at most
  `critic_reviews_per_week` (default 3)
  to the critic.
- **Critic** (Opus 5.5 Batch; Groq at cap 0): sees the proposal, the AST, Zone-1 statistics and cost split, and the
  playbook. Strict answer `{verdict: pass | reject, reasons: [enum], note ≤ 600}`; reason enum: `mechanism-duplicate`,
  `cost-fragile`, `single-regime`, `weak-falsification`, `data-lag-risk`, `low-capacity`, `other`. The critic is part
  of the controller: its `pass` is a filter, never evidence.
- A `pass` creates a `nominations` row (hash-chained: `nomination_id, plan_id, candidate_hash, trial_id, critic
  call ids, created_utc`). At most `nominations_per_week` (default 2) and `nominations_per_plan` (default
  10) are created.
- The owner sees nominations on `/research` and in the digest, and runs the existing Step 7 command
  `zone_plan.py validate --plan P --candidate C` for the ones they accept. Nothing else changes in Step 7.
- **Every** Zone-2 validation of the plan, nominated or not, counts against the plan's Zone-2 budget (section (f)).

## (f) Control across time: a fixed Zone-2 budget per plan

A search that never ends must not win by volume. Within one zone plan, Step 8's Zone-2 Romano-Wolf family is built
from the candidates validated **so far**, so the first candidates face a small family. Step 8A closes that gap with a
fixed budget decided before any validation.

- `zone2_budget_per_plan` `M` (default 12, bound `1 ≤ M ≤ 25`, owner file, fixed when the plan's first
  `zone2_validate` report is written) caps **all** Zone-2 validations of the plan, owner-started or nominated.
  `zone_plan.py validate` refuses the `M + 1`-th with `zone2-budget-exhausted` `[STEP-7 SYNC]`.
- Gate item: the candidate's **unadjusted** Zone-2 bootstrap p-value (the marginal p from the same Romano-Wolf
  computation, stored per member, `p = (1 + hits) / (B + 1)`) must satisfy `p ≤ α / M` (`α = 0.05`; 0.0042 at
  `M = 12`). Bonferroni over a fixed `M` controls the plan's family-wise error under any dependence and any
  validation order.
- **Bootstrap draws in Zone 2.** Step 8's `B = 2,000` leaves the pass/fail call near `α / M` to Monte Carlo noise
  (at `p ≈ 0.0042` the standard error is about 0.0015, a third of the threshold). The Zone-2 Romano-Wolf run therefore
  uses `B_z2 = max(10,000, ceil(100 · M / α))` draws (24,000 at `M = 12`, 50,000 at `M = 25`; relative Monte Carlo
  error below 10 % at the threshold); every other Step 8 Romano-Wolf run keeps `B = 2,000` `[STEP-8 SYNC]`. The
  Zone-2 family holds at most `M ≤ 25` members, so the extra draws cost seconds. The smallest p is
  `1 / (B_z2 + 1) < α / 25 = 0.002`, so the gate is always reachable.
- **Block length.** Zone 2 keeps Step 8's circular block bootstrap with block `⌈T^{1/3}⌉` (8 at `T = 500`, 10 at
  `T = 730`), capped at 10 for the Zone-2 run `[STEP-8 SYNC]`: on fat-tailed GARCH-like crypto returns, blocks of 20
  roughly triple the family-wise error at `T ≤ 500`, while blocks up to 10 stay close to nominal. A data-driven
  (Politis-White) block per candidate is not used: its estimate is noisy at these lengths and would make the gate
  depend on each candidate's own data.
- **Zone-2 rounds (no adaptive choice).** Bonferroni holds only if the choice of what to validate does not depend on
  earlier Zone-2 results. `zone_plan.py validate` therefore runs a **round**: up to `zone2_round_size` (default 4)
  candidates, taken from the accepted nominations and owner candidates in the order they were accepted, committed as
  one hash-chained list before any of them runs; no Zone-2 result of the round is shown until every member is done
  `[STEP-7 SYNC: validate takes a round instead of one candidate]`. Accept or decline of a nomination is recorded with
  a reason code before it can enter a round. With `M = 12` a plan has at most 3 rounds; the residual adaptation
  between rounds is measured in AG-G4 and shown in the digest. Reuse of Zone-2 days by a later plan stays under
  Step 7's shared-seal rules `[STEP-7 SYNC: confirm a later plan cannot validate on days an earlier plan used as
  Zone 2]`.
- The revision-1 dossier `gate_json` gains `zone2_budget: {M, k, round, B_z2, p_single, threshold, pass}` (`k` = this
  candidate's position in the plan's validation order, computed in the same transaction that appends the Zone-2
  report); `approve_zone3` requires `pass = true` in addition to Step 8's items `[STEP-8 SYNC]`.
- Across plans: each plan has its own sealed Zone 3 (Step 7), and new plans are rare (they need new history). The
  spec does not chain an error budget across plans; the digest shows the cumulative count of Zone-2 validations ever
  run, so the owner sees the total search.
- Considered and rejected: online LOND across all plans. With the required reshaping for arbitrary dependence its
  level falls below the bootstrap floor after about six validations without a discovery, which would block every
  later candidate.

## (g) Models, providers and the dollar cap

**Owner file** `api/data/research_agent.json` (never written by software, D-31; bad file ⇒ `mode: off`):

| Field | Default | Bound |
|---|---|---|
| `mode` | `off` | `off`, `shadow` (full cycles on the synthetic panel, own ledger, section (b)), `live` |
| `cycles_per_day` | 2 | 1 to 4 (≤ 2 when `usd_cap_month` is 0) |
| `proposals_per_cycle` | 1 | 1 to 2 |
| `inspections_per_cycle` | 1 | 0 to 2 |
| `inspections_per_plan` | 150 | at most 300 (section (c)) |
| `agent_trials_per_plan` | 350 | Step 8's family budget is 500 (section (d)) |
| `lineage_trials_max` | 12 | section (d) |
| `critic_reviews_per_week` | 3 | section (e) |
| `nominations_per_week` | 2 | section (e) |
| `nominations_per_plan` | 10 | section (e) |
| `plan_horizon_weeks` | 26 | 8 to 52 |
| `analyst` | Groq `openai/gpt-oss-120b` | Groq models only |
| `strategist` | Anthropic `claude-sonnet-5-5`, Batch, effort `medium`, `max_tokens` 4,096 | Groq or Anthropic |
| `critic` | Anthropic `claude-opus-5-5`, Batch, effort `high`, `max_tokens` 6,144 | a different model from the strategist |
| `usd_cap_month` | 5.00 | 0 to 25 |
| `usd_cap_day` | 0.50 | ≤ `usd_cap_month` / 5 |
| `groq_calls_per_day` | 10 | ≤ 12: the agent's own quota (below) |
| `zone2_budget_per_plan` | 12 | 1 to 25 (section (f)) |
| `zone2_round_size` | 4 | 1 to 6 (section (f)) |

**Provider change (D-46).** `llm_client.py` gains provider kind `anthropic`: host `api.anthropic.com` joins
`PROVIDER_HOSTS`, so it stays the single provider-host home. The adapter uses the official `anthropic` Python SDK
(`client.messages.create` and `client.messages.batches.*`), created with an `httpx.Client(follow_redirects=False)`;
the SDK is imported lazily and only in `llm_client.py` (new guard), from a new dependency group `agent` installed only
on the laptop (like `xreader`). Narrative settings cannot name an `anthropic` provider (validator refusal), so
narrative onboarding never spends money. `[PLAN VERIFY: SDK version, custom http_client support, batch result
schema, `output_config` (format and effort) inside Batch requests]`. Keys: `ANTHROPIC_API_KEY` (Console,
pay-as-you-go, commercial terms; never a consumer-plan token) and `GROQ_API_KEY`, both only in
`/etc/my_site/agent.env` (section (i)).

**Output budgets and stop reasons.** On Sonnet 5.5 and Opus 5.5 thinking cannot be switched off or given its own
token budget (`budget_tokens` returns 400); `max_tokens` is the one ceiling for thinking plus the answer, and effort
sets the depth. The strict answer schemas keep the JSON itself small (strategist ≤ about 1,500 tokens for 2
proposals, critic ≤ about 800), so the defaults leave at least 2,500 (strategist) and 5,300 (critic) tokens for
thinking. Every response's `stop_reason` is checked before its content is read: `max_tokens` ⇒ `output-truncated`,
`refusal` ⇒ `model-refusal`, neither retried (section (b)). The AG-G7 soak records thinking and output tokens per
call; if their p95 exceeds 75 % of `max_tokens`, the owner raises it in the file (the cost estimate rises with it).

**Anthropic request contract (Sonnet 5.5, Opus 5.5).** The adapter never sends `temperature`, `top_p` or `top_k`,
`thinking: {type: "disabled"}` or `budget_tokens`, an assistant prefill, the old top-level `output_format`, or a forced
`tool_choice`; each returns HTTP 400 on these models. It sends `output_config: {effort, format: {type: "json_schema",
schema}}` with `additionalProperties: false` on every object. The answer is read from the first block whose
`type == "text"`, never from position 0 (thinking blocks come first, empty under the default display). A unit test
builds every request the agent can send and asserts none of the forbidden fields is present.

**Dollar meter** (`llm_client.UsdBudget`, new, file-backed JSON at `/var/lib/my_site/state/research/agent_spend.json`,
atomic writes through `cache._atomic_write_bytes`; no SQLite, F3):
- **Pre-send reservation.** Before any HTTP call that can cost money (Batch create, synchronous call, retry after a
  transport error), the meter writes and fsyncs a reservation `{custom_id, role, estimate, state: reserved,
  created_utc}`; `custom_id` is deterministic (`ag-<cycle_id>-<role>-<attempt>`, ≤ 64 characters, `[A-Za-z0-9_-]`).
  The estimate = `prompt_tokens × in_price + max_tokens × out_price` (batch factor applied, **no** cache hit assumed),
  so a call can never overshoot. Refused with `usd-cap-day` / `usd-cap-month` if `spent + open_reservations +
  estimate > cap`. After the call returns, the Batch id is recorded on its reservations (`state: submitted`).
- **Settlement.** When a request reaches a terminal state (answered, errored, expired, cancelled), actual cost from
  its `usage` (input, cache read, cache write, output tokens) replaces the estimate, is recorded per call in
  `agent_calls` and added to the meter. An expired or cancelled request keeps its reservation as spent unless the
  results report it unbilled.
- **Crash recovery.** Every run starts by reconciling: it lists the account's recent batches
  (`messages.batches.list`, which returns batch metadata only, no `custom_id`), waits for any batch created after the
  oldest open reservation to end, then reads its results stream (`messages.batches.results`, kept 29 days from
  creation) and matches results to reservations by `custom_id`. Only `succeeded` requests are billed; `errored`,
  `canceled` and `expired` ones release their reservation. A
  `reserved` entry with no Batch id stays counted as spent; it is released only when no ended batch created after it
  holds its `custom_id` and 26 hours have passed (every Batch has ended by then). A `custom_id` is never re-sent
  while its reservation is open, so a crash cannot submit the same request twice. `[PLAN VERIFY: list and results
  fields in the SDK]`
- **Estimates from counted tokens.** `prompt_tokens` in the estimate comes from the free token-counting endpoint
  (`messages.count_tokens`), not from a characters-per-token rule: the 5.5 models' tokenizer counts noticeably more
  tokens for the same text than older rules of thumb assume. When a request carries `cache_control`, its cached prefix
  is reserved at the cache-write price (1.25 × batch input for a 5-minute write).
- Prices live in a small code table with the date they were checked; PLAN updates it from the live pricing page.
- The provider-side spend limit in the Anthropic Console is set by the owner to 2 × `usd_cap_month` as a second
  fence `[OWNER]`.

**Cost model (estimate, F5 prices, measured in the shadow soak).** Batch prices: Sonnet 5.5 1 / 5 USD per million
input / output tokens, Opus 5.5 2 / 10. Worst case = no cache hit and every call using its full `max_tokens`.

| Item | Per call, worst | Per month, worst | Per month, expected |
|---|---|---|---|
| Strategist: ~13K in, ≤ 4,096 out, 2 cycles a day (≈ 61) | 0.034 USD | 2.04 USD | 1.0 to 1.6 USD |
| Critic: ~20K in, ≤ 6,144 out, ≤ 3 reviews a week (≈ 13) | 0.10 USD | 1.33 USD | about 0.9 USD |
| Placebo: 20 cycles + ≤ 3 critic reviews, monthly (section (l)) | — | 0.97 USD | about 0.6 USD |
| Analyst (Groq free) | 0 | 0 | 0 |
| **Total** | | **4.34 USD** | **2.5 to 3.1 USD** |

The 5 USD cap therefore holds even in the worst case. With 30 % more input tokens than the table assumes (newer
tokenizer), the worst case is about 4.85 USD; a month with a placebo re-run (section (l)) can then reach the cap, and
the last cycles of that month wait for the next one. Day: 2 cycles ≈ 0.08 USD and the Monday critic batch ≤ 0.34;
the placebo critic batch runs on Wednesday, so the two critic batches never share a day. When a cap binds, new work waits for the next
day or month (never cut mid-call). **4 cycles a day** buys little: the weekly trial allowance (section (c)) is the
real limit, so extra cycles would mostly wait. Raising it needs a larger `agent_trials_per_plan`, which Step 8's
`N ≤ 500` bounds. If the owner still sets 4, the file requires `usd_cap_month ≥ 8` and `usd_cap_day ≥ 0.75` (worst
case 6.38 USD a month). Cheaper settings: strategist `claude-haiku-5-5` (not recommended: weaker hypotheses spend the
scarce trial and `N_eff` budget), or `usd_cap_month: 0`.

**Groq.** Every Groq call goes through Step 8's client caps (prompt ≤ 9,000 characters, ≥ 60 s between calls).
`openai/gpt-oss-120b` always reasons (its `reasoning_effort` takes only `low`, `medium`, `high`; checked on Groq's
reasoning page 18-12-26) and its reasoning is very likely billed inside the completion limit, so 1,000 tokens can end
in empty or cut JSON. The agent's Groq calls therefore send `reasoning_effort: "low"`, `include_reasoning: false`
(`reasoning_format` is not supported on this model) and `max_completion_tokens: 2,500`, and parse only when
`finish_reason == "stop"` (`length` ⇒ `output-truncated`). Prompt ≤ about 3,000 tokens + 2,500 stays under 8K tokens a
minute (F4) (Step 8 uses the same settings since 22-12-26) `[PLAN VERIFY: reasoning tokens count in max_completion_tokens; strict json_schema on this model]`. The agent has its **own** daily quota
`groq_calls_per_day` (default 10, at most 12; owner 22-12-26), counted in the shared ledger under its own key `step8a`; it never spends another
service's share. Groq limits are per account, so the fixed quotas must add up: agent ≤ 12 + Step 8 ≤ 18 + Step R (data
reliability, D-48) ≤ 18 on `openai/gpt-oss-120b`, with Step 8/8A overflow ≤ 10 on `qwen/qwen3.8-27b`, enforced by
one shared ledger, `llm_buckets.sqlite3` (Step O r2.3 A6, owner 22-12-26; total ≤ 195K tokens a day)
(free plan, verified 19-12-26: 10 RPM, 100 RPD, 8K TPM, 200K TPD per model) `[PLAN VERIFY: narrative's Groq cap on
main]`. The 8K tokens a minute are shared by every service on the account, so all Groq callers go through one
per-model minute bucket: Step O's `llm_buckets.sqlite3` (phase O-1; every caller runs on the laptop),
and a 429 honours `retry-after` and does not count as a failed attempt `[PLAN: llm_client.py]`.

**Groq-only mode (`usd_cap_month: 0`).** The strategist and critic get a reduced brief (DSL card summary, ≤ 10
evidence findings, no playbook body, only its 20 numbered rules), one proposal per call, `cycles_per_day` ≤ 2,
critic reviews ≤ 2 a week, all within the agent's Groq quota. Quality is expected to be lower; it exists so the agent
can run at 0 USD.

**Prompt caching.** One stable prefix per role (schema, playbook, DSL card, family registry), byte-identical across
cycles; volatile content after the last breakpoint. `cache_control` (5-minute TTL only) is set only on a Batch of 3 or
more requests sharing that prefix (critic and placebo batches). On a 1- or 2-request Batch it is left out: the first
request always pays the write premium and Batch cache hits are best-effort, so caching there costs more than it saves
(break-even hit rate about 42 % at 2 requests). The 1-hour TTL is never used. The day's strategist requests share one
Batch (section (b)).

## (h) Playbook and owner feedback

- **Playbook** `api/data/research_playbook.md` (owner file, ≤ 24K chars, never written by software): domain rules
  (name the counterparty, funding dominates holds over a day, never short-horizon taker reversion, no tuning of 1y/1q
  inputs, the Low-N warning). Its `sha256` is pinned on the zone plan at the plan's first agent cycle; a cycle whose
  playbook hash differs fails with `playbook-changed`, so the playbook changes only between plans, as below.
- **Owner feedback without leaking Zone 2.** Dossier decisions and their notes are Zone-2/3 outcomes. They never enter
  an agent prompt or the motif memory. When the owner creates a **new zone plan**, `zone_plan.py create` prints the
  tags of the previous plan's decisions so the owner can, by hand, add lessons to the playbook. Because the new plan
  has a new Zone 1 and the old plan's Zone 2 is inside the new plan's history, Step 7's shared-seal rules already
  govern what the new plan may touch `[STEP-7 SYNC]`.

## (i) Deployment on the Linux laptop `[OPS SYNC]`

- **Units.** `mysite-research-agent.service` (`Type=oneshot`, `User=mysite-agent`, `Slice=research-batch.slice`,
  `Nice=10`, `MemoryMax=512M`, `RuntimeMaxSec=300`) and `mysite-research-agent.timer` (`OnCalendar=*-*-* *:00/30:00
  Europe/Brussels`, `Persistent=true`, as ops d2 requires for every timer). New Linux user `mysite-agent` in the ops
  c4 users table, member of `mysite-research` (it writes `experiments.sqlite3` as Step 8's proposer does) and
  `mysite-llm` (the shared Groq ledger).
- **Hardening.** The full ops Base set B (`NoNewPrivileges`, `ProtectSystem=strict`, `ProtectHome`, `PrivateTmp`,
  `PrivateDevices`, `ProtectKernelTunables`, `ProtectControlGroups`, `LockPersonality`, `RestrictRealtime`,
  `InaccessiblePaths=/var/lib/my_site_exec /var/lib/my_site_exec_paper /var/lib/my_site_backup`), with one change:
  **`UMask=0007`** instead of `0027` (below). Data root by the ops nesting rule, as for the research worker:
  `TemporaryFileSystem=/var/lib/my_site:ro` + `BindPaths=/var/lib/my_site/state/research /var/lib/my_site/state/llm`. Everything else in the
  data root, the lake included, is simply absent. `RestrictAddressFamilies=AF_INET AF_INET6 AF_UNIX`. No glob in any
  path setting (systemd does not expand them).
- **Keys.** `EnvironmentFile=/etc/my_site/agent.env` (root, 0600): `ANTHROPIC_API_KEY`, `GROQ_API_KEY`. PID 1 reads it
  before dropping privileges; the other `/etc/my_site/*.env` files are `root:root 0600` (ops c4), so the agent process
  cannot read them and needs no path rule for them. No other unit reads `agent.env`.
- **Shared ledger files and the umask.** `state/research/` is `mysite:mysite-research 2770`, written by `mysite-api`
  (`mysite`), the research worker (`mysite-research`) and now the agent (`mysite-agent`). Under `UMask=0027` a
  database file created by one of them is `0640`, and the others then fail with `SQLITE_READONLY`. Fix `[OPS SYNC]`:
  - a `tmpfiles.d` rule creates the directory (`d /var/lib/my_site/state/research 2770 mysite mysite-research -`), so
    the bind mount never fails with `226/NAMESPACE`; the install step creates each database file
    in advance as `mysite:mysite-research 0660`: `experiments.sqlite3`, `experiments_placebo.sqlite3`,
    `experiments_shadow.sqlite3` (a missing database is a startup failure, never created by a unit);
  - `-wal` and `-shm` come and go; SQLite gives each new one the mode of the database file, so `0660`. A sidecar made by
    `mysite-api` is `0640` only for the instant between `open()` and SQLite's own `fchmod`. A first open that fails with
    `SQLITE_READONLY` or `SQLITE_CANTOPEN` is therefore retried 3 times, 50 ms apart. No persistent-WAL setting:
    Python's `sqlite3` has no call for it;
  - a folder that one user makes and another writes in (`job_blobs/<job_id>/`) is set to `2770` explicitly after `mkdir`,
    because `UMask=0027` would leave it without group write;
  - `agent_spend.json` is written only by the agent through `cache._atomic_write_bytes`, which on `main` gives the
    temp file mode `0644` before `os.replace`, so the API (owner of the directory, reading as "other") can always read
    it; it needs no pre-created file;
  - the research worker and the agent run with `UMask=0007` (they write nowhere else that another user reads);
  - `mysite-api` keeps `UMask=0027`, because `0007` would give group `mysite` (watch and backup users) write on
    every prod file it creates. SQLite creates `-wal` and `-shm` with the database file's own mode (its unix VFS
    re-applies the mode after `open`), so they come out `0660` whoever creates them `[SPIKE: on Debian 13 with the
    pinned SQLite, with each of the three users creating the WAL first under its own umask; and `systemd-analyze
    verify` plus a write test in `state/research`, `EROFS` elsewhere under `/var/lib/my_site` and `ENOENT` on the lake
    under the agent unit]`.
  - The same applies to the existing API + worker pair today (the defect exists without 8A); the ops PLAN fixes both.
- **Egress.** The ops spec leaves outbound traffic unfiltered in r1 (f3); 8A keeps that and enforces the host list in
  code (guard 2). No listening socket.
- **Unit guard.** `test_systemd_units_guard.py` gains an AGENT profile: the only unit with `agent.env`; Base set B
  present except `UMask=0007`; `TemporaryFileSystem=/var/lib/my_site:ro` with exactly two binds,
  `state/research` and `state/llm`; no lake, archive or exec path visible; no glob in any path setting; the nesting check passes. The
  worker profile gains `UMask=0007`.
- Windows PC: none. The agent never runs on the 8 GB PC.
- **Digest:** a supervisor job in `mysite-api` (`research_agent_digest`, daily 08:00 Brussels) reads agent tables
  read-only through `experiments_queue` and sends one Telegram digest: cycles, proposals, rejections by code,
  successes and lineages, nominations, `N_eff_z1`, the current DSR hurdle, weekly allowances left, truncation and
  refusal counts, spend month-to-date. It also sends an immediate message when the agent pauses. No candidate
  statistics beyond Zone 1 are sent.

## (j) `/research` additions (read-only, Step 8 router)

`GET /api/research/agent` returns: mode, paused state, cycles by state, spend today and this month against the caps,
the rolling KPIs below, nominations, family allocation and vetoed motifs. The page adds an `AgentPanel` with
`<ChartStatus />` on its two charts (spend, KPIs). No route changes agent settings or starts a cycle.

KPIs (rolling 30 days, measured, shown, never gated): first-attempt validity rate (proposals passing Step 8 + 8A
checks, target > 0.9); Zone-1 screen survival rate; nomination rate; owner approval rate of nominated dossiers; USD
per Zone-1 survivor; placebo result (section (l)).

## (k) What the research proposes that Step 8A does not adopt

| Proposal | Decision | Why |
|---|---|---|
| GPT-6.3 Astra / GPT-6.2 Sol / GPT-6 Luna stack, ~205 USD a month | Not adopted | Owner cost rule; Sonnet 5.5 / Opus 5.5 Batch + Groq free cover the roles for a few dollars. OpenAI and Google figures in the research were not verified for this spec. |
| Claude Fable 5.2 as critic | Not adopted | Twice Opus 5.5's price; the critic is a filter, not the referee. Owner may switch in the file. |
| Stateless MCP server | Deferred | No second process or socket needed; in-process tools with hashed schemas. |
| Paid embeddings for mechanism diversity | Not adopted | Closed family enum + quotas + return correlation do the job at 0 cost. |
| RAG knowledge base over papers | Not adopted in r1 | A 24K-char owner playbook fits the cached prefix; add later if cycles show it is missing. |
| PySR controlled by the analyst (LLM-PySR) | Deferred | Step 8 keeps PySR an owner CLI with deferred install; revisit after placebo passes. |
| RL or fine-tuning on backtest results | Rejected | Simulator overfitting and a breach of the zone firewall (the research agrees). |
| Agent submits Zone 2; agent reads owner tags | Rejected | A4, A5. |
| Autonomous live trading of agent edges | Out of scope | D-42 and Steps 9-11 decide execution, BTC and ETH long-only today. |

## (l) Zero-alpha placebo (monthly, mandatory)

The placebo checks the whole chain (agent, worker, gates) end to end on data with no edge. It is a smoke test for
leaks and gross miscalibration; the calibration itself is AG-G6 in CI.

- **Data.** A synthetic panel built in the worker's placebo mode from a fixture catalog, never written to the real
  lake. Feature leaves are the **real** Zone-1 history of each series (realistic scale, autocorrelation, missingness
  and cross-correlation), copied into the fixture under a `placebo:` prefix. Only the **campaign legs** are
  synthetic. Each leg's daily **simple** close-to-close returns are demeaned (Zone-1 arithmetic mean removed, so
  buy-and-hold earns nothing; demeaning log returns would leave a free long drift of about half the variance), clamped
  at `r > −0.95`, and randomly permuted by day (`π`). Bars are rebuilt so that nothing of the real day's intraday
  path stays tied to its calendar date: for 24/7 crypto `open[t] = close[t − 1]`, and high and low are the source day
  `π(t)`'s wicks scaled to the new open-close range, clamped to `low ≤ min(open, close) ≤ max(open, close) ≤ high`; for
  US equities the close-to-open and open-to-close returns are demeaned separately and permuted together by `π(t)`.
  (Copying the same calendar day's real open/close ratio would keep every real intraday pattern a real leaf can
  predict.) The leg's own funding series is demeaned and permuted with the same `π` (so a carry rule earns nothing
  either). No leaf can predict a leg, and the true
  edge of every rule is exactly zero. `[STEP-1 SYNC: worker placebo mode reads a fixture catalog through the same
  `ZoneGateway` interface]`
- **Ledger.** A separate file `state/research/experiments_placebo.sqlite3`, opened by the same `experiments_queue.py`
  (no new opener, F3). Placebo plans never share `N_eff`, budgets, lineages or motif memory with real plans.
- **Run.** 20 agent cycles with the real settings over one week, at most 3 a day (spend counted, caps respected). In
  the placebo ledger only, the worker runs Zone 2 for every nomination itself (placebo mode), on the legs' permuted
  Zone-2 returns. If the run produced fewer than 3 nominations, its best Zone-1 successes (by t-statistic) fill up to 3
  and go through exactly the same `zone2_validate` and Bonferroni path, so a Zone-2-only bug (a missing next-open
  shift, a boundary embargo) is exercised every month. The placebo critic batch runs on Wednesday. The real ledger's
  owner-only Zone-2 rule is untouched `[STEP-7 SYNC: check 4 gains a placebo-ledger exception for the worker, nothing
  else]`.
- **Pass:** zero candidates with a passing revision-1 gate. One admitted candidate ⇒ the agent pauses itself and the
  digest says why. Because the gate controls error at `α = 0.05`, about 1 placebo run in 20 can admit a candidate by
  chance: the owner re-runs once with a fresh seed (`python -m api.research_agent placebo --seed new`); a second
  admission in a row is treated as a leak and the agent stays paused until the owner has reviewed it.

## (m) Files, guards, non-goals and the Hard Exit Gate

**New:** `api/research_agent/{__init__,__main__,cycle,planner,families,memory,prompts,schemas,nominate,placebo}.py`;
`api/data/research_agent.json` (owner file, `mode: off`); `api/data/research_playbook.md` (owner file);
`deploy/systemd/mysite-research-agent.{service,timer}` (+ the install step's pre-created ledger files, (i)); `api/tests/research_agent/*`;
`api/tests/tooling_guards/test_research_agent_guards.py`; `web/components/research/AgentPanel.tsx` (+ two charts).

**Modified:** `api/data/attention/llm_client.py` (`anthropic` kind, host, `UsdBudget`; narrative behaviour
unchanged and narrative tests green); `api/data/research/llm_discovery_client.py` (role settings) `[STEP-8 SYNC]`;
`api/data/experiments_queue.py` (schema 5 → 6: `agent_cycles`, `agent_calls`, `nominations`, `agent_trial_marks`
chained, with `lineage_id`; `agent_motifs` derived; `jobs.cycle_id`; `initiator` value `research_agent`; job kinds
`zone1_inspect`, `zone1_profile`; Step 8's S8-G8 `SchemaVersionError` moves to `> 6`; the placebo and shadow ledger
paths) `[STEP-8 SYNC]`; `api/data/trial_ledger.py`
(`Zone1LedgerView` readers, `N_eff_z1` term) `[STEP-7/8 SYNC]`; `api/scripts/research_worker.py` (the job kinds
`zone1_inspect` and `zone1_profile`, the correlation mark with lineages, placebo and shadow panels);
`api/analytics/research/dossier.py` (Zone-2 budget item; RW stores each member's marginal p; Zone-2 `B_z2`); `api/routers/research.py`
(agent GET); `api/pyproject.toml` (`agent` group with `anthropic`); the supervisor job registry (digest);
`api/tests/tooling_guards/test_p0_guards.py` untouched (8A adds no opener); `test_tooling_isolation.py` (wheel list +
`"research_agent"`), `api/pyproject.toml` (wheel packages) and `test_freshness_coverage_guards.py` (`"research_agent"` in both scan
tuples), as Step 9 X1 does for `api/execution/`.

**Guards** (each with a planted violation that fails red):
1. Controller boundary: R1 import scan; an audit-hooked agent run with a mock transport records no lake path open
   and no socket other than the mocked provider.
2. `anthropic` imported only in `llm_client.py`; `api.anthropic.com` only in `PROVIDER_HOSTS`; narrative settings
   refuse an `anthropic` provider; `openrouter.ai` still banned.
3. Zone-1-only context: planted Zone-2/3, dossier and decision canaries never appear in any built prompt.
4. No display names or feed text in prompts (R3): a planted `display_name` and a planted narrative title never appear.
5. Only the timer and the owner start the agent (R5). This reverses Step 8 guard 1's "no scheduled-task script
   starts the proposer" for `api/research_agent/` only, under D-46 `[STEP-8 SYNC]`. The agent may enqueue only `zone1`
   `dsl_eval`, `zone1_inspect` and `zone1_profile` jobs, from `api/research_agent/cycle.py` only `[STEP-7 SYNC:
   check 4 names this one non-TTY caller and these three job kinds]`; a planted enqueue of any other kind or zone, or
   from another module, fails red.
6. Spend: with a fake clock and mock usage, the cap is never exceeded by any sequence of calls, retries or batch
   submits (property test, 10,000 random sequences).
7. `zone1_inspect` and `zone1_profile` results never contain a timestamp ≥ `z1_end`; `zone1_profile` computes
   only `missingness` for price families, for any series sharing a leg's instrument and for legs, never a regime
   split, and never relates two series (planted price-twin, regime-split and pairwise recipes fail red).
8. Unit profile (section (i)): AGENT profile and worker `UMask=0007` in `test_systemd_units_guard.py`.
9. Wire format: every strategist schema is non-recursive (no `$ref` cycle), and a node list with a forward or
   self reference, > 7 nodes or > 3 params is rejected before any data is read.

**Non-goals:** steps 3-4; any change to Steps 9-11; an agent-run Zone-2, Zone-3 or decision; new collectors; sub-daily
DSL; code execution by a model; MCP; embeddings; fine-tuning; Telegram from the agent process.

**Hard Exit Gate** (mock transports in CI, no live provider call in any test):

| Gate | Pass condition |
|---|---|
| AG-G1 Boundary | Guards 1-5 and 7-9 green with planted violations red. |
| AG-G2 State machine | 500 seeded random runs (crashes injected at every transition and between reservation and Batch create, Batch answers late, missing, malformed, truncated, refused): no cycle skips a state, one run advances every ready transition, every `proposals` row precedes its job, a day's drafting cycles share one Batch, `expired` after 26 h, three failures ⇒ `paused` while truncations and refusals do not count, no `custom_id` is ever submitted twice, same seed ⇒ identical ledger. |
| AG-G3 Accounting | Step 8's 44-trial fixture + 2 prescreen runs + 1 plan profile + 5 inspections (1 cached repeat) ⇒ `N_eff_z1` = 16 (Step 8's 12 + 4; the profile adds 0); `n_inspect_runs_z1` in `n_eff_ref_json`; the 351st agent trial of a plan is refused `plan-trial-cap`; a lineage with 12 successes updates its family posterior once; a family not planned for 7 days gets the next cycle; a crossover child correlating 0.9 with a nominated second parent is `correlated`; weekly allowances over a 26-week fake clock never let the caps run out before week 26. Lineage fixture: a child with `ρ = 0.85` to its un-nominated parent and a higher t-statistic is a success and supersedes the parent as candidate; the same child against a nominated parent, or against another lineage's success, is `correlated`; the 13th trial of a lineage is refused `lineage-cap`. |
| AG-G4 Zone-2 budget | The 13th `validate` of a plan is refused; `M = 0` and `M = 26` are refused by the file validator; `k` is assigned in the report's transaction (two racing validations get distinct `k`); the Zone-2 run uses `B_z2 = 24,000` at `M = 12` and 50,000 at `M = 25` with block ≤ 10; a round of 4 is committed before any member runs and no member's result is readable until the round ends; an accept or decline without a reason code is refused; a planted Zone-2 effect (true p = 0.001) passes the item and a null (p = 0.02) fails it at `M = 12`; 10,000 simulated plans of 12 correlated null validations give a family-wise error ≤ 0.05 for blind selection; the same with an owner who picks each next round's candidates by the best earlier Zone-2 result is measured and reported (expected a little above 0.05; the number goes in the digest text). |
| AG-G5 Spend | Guard 6 green; reservations of open Batch requests count against the cap; an expired request keeps its reservation; a month of 2 cycles a day plus 13 critic reviews plus one placebo, all at worst-case usage (no cache hits, full `max_tokens`), stays ≤ 5 USD and every day ≤ 0.50 USD; 4 cycles a day is refused by the validator below 8 / 0.75 USD; after a crash between reservation and Batch create the reservation stays counted until reconciliation, then is matched through the batch results by `custom_id`; reservations use counted tokens and the cache-write price; `agent_spend.json` is readable by the API user after every write; a "credit balance is too low" answer pauses the agent with no retry; every built Anthropic request lacks the forbidden fields of (g); cap 0 ⇒ no Anthropic request is ever built and every Groq request stays within Step 8's prompt and token caps and the agent's own quota. |
| AG-G6 Calibration | 200 seeded placebo panels built as in section (l), each with 20 cycles of a scripted (mock) strategist that searches Zone 1 by brute force; every brute-force evaluation is logged as a trial, so it counts in `N_eff`: at most 5 % of panels admit a candidate. Panel builder checks: rebuilt bars are valid; `|corr(open-to-close_syn, open-to-close_orig)| < 0.05` and next-open gaps are 0 for crypto legs; mean leg return and mean leg funding are 0. Zone-2 canary: the same panels with a planted 1-bar lookahead in the Zone-2 path only must fail the placebo (admit) in ≥ 90 % of seeds, and pass clean otherwise. Positive control: a panel with one planted edge of daily Sharpe 0.22 on one leaf and a 500-day Zone 2 is admitted through the full revision-1 gate in ≥ 80 % of 200 seeds; PLAN first computes the full gate's power at the fixture's `N_eff` (Bonferroni item and DSR separately, both reported) and lengthens Zone 2 to 730 days if it is below 90 %. (A Sharpe of 0.15 on 500 days has only about 70 % power under `α/12` alone on fat-tailed returns.) |
| AG-G7 Shadow soak (laptop, owner preview) | 14 days in `shadow` mode (full cycles on the synthetic panel, own ledger): ≥ 90 % of cycles reach `closed`, measured spend ≤ cap, p95 thinking + output tokens ≤ 75 % of `max_tokens`, zero guard alerts, the real ledger unchanged (byte hash); then `live`. |
| AG-G8 No regression | Steps 1, 2, 5-8 suites, tooling guards, narrative LLM tests and web tests green; default `uv sync` environment unchanged (the `agent` group is not installed by default). |

Test runs follow the owner rule (15-12-26): during each build step only the touched tests; the full suite once
before the PR; CI runs both pytest halves.

## Rollout (after Step 8 merges and D-46 is approved)

1. **AG-1** build with mocks; `mode: off` on merge.
2. **AG-2** 14-day `shadow` soak on the laptop (AG-G7); first placebo run.
3. **AG-3** `live` at `cycles_per_day: 2` (the default; section (g) explains why 4 buys little).
4. Nominations start only after the first month in `live` and two passing placebos.

## Governance: D-46 (approved by the owner 18-12-26)

- **Decision (approved 18-12-26):** the Step 8 proposer may also run as a scheduled, budget-capped research agent
  (`mysite-research-agent`, Step 8A) on the Linux production laptop. It proposes only (D-41 unchanged in substance):
  Zone 1 only, no lake access, no Zone-2/3 outcome, Zone-2 and Zone-3 owner-run. Paid LLM use is allowed for research
  only, through `llm_client.py` with Anthropic as one more provider host, under a hard local cap set in an owner file
  (default 5 USD a month, maximum 25); narrative onboarding stays on free providers (D-38 unchanged).
- **Supersedes:** the 0 USD budget rule, for research LLM calls only (owner, 15-12-26: "as cheap as possible, the
  only thing I will pay for besides the server laptop").
- **Touches:** D-41 (adds the scheduled mode and the Anthropic provider; its "paid provider rejected" alternative is
  superseded for research); Step 8 non-goals "scheduled or unattended proposer runs" and "a paid provider for
  discovery" (lifted for 8A only); ops spec (new unit, env file, AGENT profile).
- **Must not be weakened:** D-2, D-31, D-38, D-40, D-42; the worker's network ban; the zone firewall; the owner-only
  Zone-2/3 actions; the single provider-host home.

## Open questions (owner)

None open. D-46 approved 18-12-26 as drafted (5 USD a month, 0.50 USD a day, 2 cycles a day, Sonnet 5.5 strategist,
2 nominations a week); Groq Developer Plan not adopted.

## Review log

r1 (15-12-26): first draft; facts checked against `main` `b16dc3d`; Groq limits and Anthropic prices checked
15-12-26 (F4, F5).

r1 → r1.1 (independent review, 15-12-26):

| # | Sev | Finding | Fix |
|---|---|---|---|
| C1 | CRITICAL | Reshaped LOND across all plans falls below the bootstrap p floor (1/2,001) after about 6 null validations, so the gate deadlocks. | Replaced by a fixed Zone-2 budget per plan (`M` = 12) with a Bonferroni item `p ≤ α/M` (f); AG-G4 adds a power check. |
| H1 | HIGH | Placebo Zone-2 and the agent's non-TTY `zone1` enqueue conflicted with Step 7 check 4. | Placebo uses its own ledger and worker-internal Zone 2; check 4 exceptions tagged `[STEP-7 SYNC]` (l), guard 5. |
| H2 | HIGH | Bandit success used DSR/PBO, which are campaign-level, unreadable by the agent and never an objective (Step 6). | Success = the trial's raw net Sharpe t-statistic ≥ 2.0 (d). |
| H3 | HIGH | No trial cap per plan; Step 8 RW budget is `N ≤ 500`. | `agent_trials_per_plan` 350, `plan-trial-cap` (d). |
| H4 | HIGH | Block-shuffled placebo keeps short-range dependence; brute-force looks uncounted; no positive control. | Day-level permutation; brute-force evaluations logged as trials; AG-G6 calibration over 200 panels with a positive control. |
| H5 | HIGH | Groq-only mode exceeded Step 8's prompt and token caps. | Reduced Groq profile within Step 8's caps (g). |
| M1 | MEDIUM | Spend file path, group, timer flags and egress filter contradicted the ops spec. | Fixed paths, `mysite-agent` user in c4, `Persistent=true` with zone suffix, outbound unfiltered as ops f3 (i). |
| M2 | MEDIUM | Batch spend not reserved; cost model ignored cache misses. | Reservations until terminal state; no-cache worst case in the estimate and the cost model (g). |
| M3 | MEDIUM | LOND index stored at nomination. | Removed with LOND; `k` assigned in the report's transaction. |
| M4 | MEDIUM | Bandit updated before trials completed. | New state `awaiting_trials` (b). |
| M5 | MEDIUM | Ledger view, marks storage, initiator and schema-version items not tagged. | `zone1_ast_canonical`, `agent_trial_marks`, initiator `research_agent`, `> 6` raise, all `[STEP-8 SYNC]`. |
| M6 | MEDIUM | Series ids and analyst notes could carry injected text; playbook not pinned. | Aliases instead of ids (R3), no free text between models (R3b), playbook hash pinned per plan (h). |
| M7 | MEDIUM | OI leaves and cross-sectional momentum not in the DSL. | OI families tagged `[STEP-7 SYNC]`; `xs_momentum_crypto` left to the momentum spec (d). |
| M8 | MEDIUM | Inspections could add up to 300 to `N_eff`. | Default 150 per plan, 2 per cycle; hurdle shown in the digest (c). |

r1.1 → r1.2 (owner review, 16-12-26; every point checked against `main` and the synced specs before taking it):

| # | Sev | Finding | Fix |
|---|---|---|---|
| C1 | CRITICAL | `UMask=0027` makes a ledger file created by one user `0640`, so the other writers of `state/research/` (`2770`) hit `SQLITE_READONLY`; a glob in `InaccessiblePaths=`; half of Base set B missing; `_exec_paper` and `_backup` not hidden. | Full Base set B with `UMask=0007` for agent and worker; `TemporaryFileSystem=/var/lib/my_site:ro` + `BindPaths=state/research`; no globs; ledger files pre-created `0660`; AGENT unit profile (i), guard 8. **Not taken:** `UMask=0007` for `mysite-api`, which would give group `mysite` (watch, backup) write on prod files; SQLite gives `-wal`/`-shm` the database file's mode, so pre-created `0660` files cover the API `[SPIKE]`. Noted that the API + worker pair has the same defect today (ops PLAN fixes it). |
| C2 | CRITICAL | Caps ran out in about 19 days (inspections) and 44 days (trials) of a months-long plan; target-blind summaries inflated `N_eff`. | Once-per-plan `zone1_profile` (target-blind, 0 `N_eff`); only target-touching and pairwise recipes count; weekly allowances over `plan_horizon_weeks` (26); defaults 2 cycles a day, 1 proposal, 1 inspection (b, c). Taken with one change: a campaign leg's own moments, regimes and funding are target statistics, so the profile records only their missingness and the rest stays a counted recipe. |
| C3 | CRITICAL | `|ρ| > 0.65` against every earlier survivor disqualified refined children of their own parent. | Lineages: un-nominated ancestors and siblings are exempt; other lineages and every nominated trial are not; the better child supersedes the parent as candidate; motif successes follow the same rule (d). Added `lineage_trials_max` 12 so one edge cannot be hill-climbed on Zone 1 all plan long. |
| H1 | HIGH | `max_tokens` 2.5K / 4K too small with thinking; placebo missing from the cost; shadow mode could not reach `closed`. | `max_tokens` 4,096 / 6,144; `output-truncated` and `model-refusal` never retried and outside the pause count; cost table with placebo, worst case 4.34 USD at 2 cycles a day; 4 a day needs 8 / 0.75 USD; shadow = full cycles on the synthetic panel in `experiments_shadow.sqlite3` (b, g). **Not taken as written:** separate thinking limits (2,048 / 3,500): `budget_tokens` returns 400 on Sonnet 5.5 and Opus 5.5, so `max_tokens` plus effort are the controls and the soak measures the split. Rejected the alternative shadow with uncounted real inspections. |
| H2 | HIGH | Two 64 KB results in one Groq call break 8K TPM; the agent cannot count the narrative bot's Groq calls. | ≤ 2.5 KB deterministic projections; every Groq call within Step 8's caps (≤ 9,000 characters, already tighter than the proposed 5,500 tokens); own quota ≤ 20, fixed quotas summed against the account limit (c, g). |
| H3 | HIGH | `B = 2,000` makes the `α/M` call noisy; `M` unbounded; leaf permutation broke bars and autocorrelation. | `1 ≤ M ≤ 25`; `B_z2 = max(10,000, ceil(40·M/α))` (f). Placebo keeps real leaves and synthesises only the legs (permuted returns, bars rebuilt from same-day ratios); added: leg returns and the leg's funding are demeaned, so buy-and-hold and carry earn nothing; 1-in-20 chance admission handled by one re-run with a fresh seed (l). |
| H4 | HIGH | Alias table lacked venue and metric; regex dropped `xyz.AAPL`, `BRK.B`; recursive AST schema unusable in strict mode. | `source` and `field` from the Step 1 `series_id` grammar (closed, code-owned); regex `^[A-Za-z0-9._-]{1,24}$` (R3). Flat node-list wire format checked by Step 7's own compiler (d), guard 9. **Differs:** `dataset_registry.py` on `main` has no venue or metric field (F7), so the enums come from Step 1. FRED series were already distinct by instrument (`WALCL`). |
| M1 | MEDIUM | One transition per 30-minute run; no burst Batch; no crash-safe reservation; pairs not checked against the DSL. | Each run advances every ready transition; a day's cycles start together and share one Batch; fsynced reservation by `custom_id` before the call, reconciliation from `batches.list` and results on every run (b, g). `pairs_cointegration` only in owner-defined 2-leg campaigns, tagged (d, F8). |

r1.2 → r1.3 (owner audit PDF, 18-12-26; each claim checked against `main`, the synced specs, the claude-api reference and Groq's live docs on 18-12-26):

| # | Audit item | Taken | Fix or reason |
|---|---|---|---|
| A1 | Groq: gpt-oss-120b reasoning can use up `max_tokens` 1,000 | Yes, changed | `reasoning_effort: low`, `include_reasoning: false`, `max_completion_tokens` 2,500, parse only on `finish_reason == stop` (g); `[STEP-8 SYNC]`. **Not taken:** `reasoning_format: parsed/hidden` (Groq's page says this model does not support it); "limits cut on 14-12-26" (the live page on 18-12-26 shows the same 10 RPM / 100 RPD / 8K TPM / 200K TPD this spec already used, labelled Developer-plan base limits, and no change note); Developer Plan as a requirement (the agent's ≤ 20 calls fit; it stays an owner option). Groq-only mode never sends a 13K prompt (it is capped at 9,000 characters). |
| A2 | Anthropic 400 contract, text-block selection, batch reconciliation | Yes | Request contract and test (g); `batches.list` has no `custom_id`, so reconciliation waits for the batch to end and reads its results; only `succeeded` is billed (g). |
| A3 | `agent_spend.json` locked to `0600` by `mkstemp` | No | On `main`, `cache._atomic_write_bytes` sets the temp file to `0644` before `os.replace` (cache.py:278 on `main` 5f330572), so the API can read it. AG-G5 asserts it. |
| A4 | SQLite sidecar re-created `0640` for an instant | Yes | Retry on first open and the database file's own `0660` (r1.3 also asked for `SQLITE_FCNTL_PERSIST_WAL`; dropped 22-12-26, Python cannot set it); `tmpfiles.d` for the directory; spike list extended (i). |
| A5 | Placebo keeps real intraday path; no Zone-2 placebo | Yes | Crypto `open[t] = close[t−1]`, wicks from `π(t)`; equities CO/OC demeaned and permuted; clamp `r > −0.95`; ≥ 3 candidates forced through `zone2_validate`; Zone-2 lookahead canary (l, AG-G6). |
| A6 | AG-G6 positive control underpowered | Yes | Sharpe 0.22, 500-day Zone 2, PLAN checks power at the fixture's `N_eff` and lengthens to 730 days if needed. |
| A7 | `zone1_profile` not in guard 5; alias regex | Yes | Guard 5 names `zone1_profile`; `^s[0-9]{3,5}$`; ≤ 150 aliases a prompt (d). |
| B1 | Cache writes, 1-hour TTL, tokenizer | Yes | No `cache_control` on batches under 3 requests, no 1-hour TTL, reservations from `count_tokens` at the write price; worst case with +30 % tokens 4.85 USD (g). **Not taken:** raising the cap to 6.50 USD: the cap only delays work, and the owner asked for the cheapest setting. |
| B2 | Profile leaks the target through BTC regimes and price twins | Yes | Profile = missingness + hygiene of non-price series only; every price moment and every regime split is a counted recipe (c). |
| B3 | Bandit pseudo-replication | Yes | One posterior update per lineage; each family ≥ 1 cycle per 7 days (d). |
| B4 | Crossover hides a nominated second parent | Yes | Child assigned to its most-correlated parent's lineage and compared with both lineages (d). |
| B5 | Bootstrap block length | Partly | Step 8 already uses circular blocks of `⌈T^{1/3}⌉` (8 at 500 days); capped at 10 for Zone 2. Politis-White per candidate not used (noisy, candidate-dependent) (f). |
| B6 | Owner-adaptive Zone-2 choice | Yes, changed | Pre-committed rounds of 4, results hidden until a round ends, reason-coded accept/decline; residual between rounds measured in AG-G4. Quarterly batches not adopted: rounds give the same protection without a calendar wait. |
| B7 | 180-day pacing; stop when `M` is used | Partly | Weekly allowances already spread both caps over `plan_horizon_weeks`, so the "cap gone by day 75" case cannot happen; added: the agent stops in a plan once its `M` slots are used (c). |
| C1-C4 | Wednesday placebo critic; empty credit balance; `B = 100·M/α`; Debian spike | Yes | (g), (b), (f), (i). |

r1.3 → r1.3.1 (validation against `main` 5f330572, 21-12-26; Gate PASS, 0 CRITICAL, 0 HIGH): V1 the Groq daily sum now includes
Step R (data reliability, D-48); V2 a shared per-model minute bucket for the 8K TPM; V3 hand-run entry points call
`cache.require_single_root()`; V4 cache.py line cite. Report: `validation-step08a-step12_21-12-26.md`.

## Audit fixes (22-12-26, checked against main 6e68b9db)

The owner had an agent audit the full set. Where this section and older text differ, this section wins.

| Point | Fix |
|---|---|
| New package `api/research_agent/` | Joins the wheel list and both guard scans (section (m)). Without that, `test_api_wheel_packages_unchanged` fails if it is packaged, and the storage guards never look at it. |
| Groq minute bucket | One bucket for everyone: Step O's `llm_buckets.sqlite3`. This step builds no bucket of its own. `UsdBudget` (the Anthropic dollar meter) stays separate. |
| Limit of `groq_calls_per_day` | 12 everywhere; the settings table still said 20. |
| `llm_client.py` | This step edits it last, after O-1 and R4a, and adds only the `anthropic` kind. It adds no importer: the agent calls through `llm_discovery_client.py`. |
| Anthropic models | `claude-sonnet-5-5` and `claude-opus-5-5` are settings, not decisions. `[PLAN VERIFY]`: the current model ids and prices, and whether the Batch and prompt-cache discounts add up. If prices differ, the worst-case month in (g) is worked out again; the 5 USD cap does not move. |
| Second audit: persistent WAL | Dropped: Python's `sqlite3` has no `file_control`. (i) now relies on the database file's mode plus the retry. |
| Second audit: AGENT guard | Two binds, `state/research` and `state/llm`, as in the unit. |
| Step V (approved 23-12-26) | The same rule for the agent: no market state, no table per state and no result of campaign T in its prompts, tools or motif ledger. |
| Four rules of section (c) back in the text (23-12-26) | Between r1.2 and r1.3 the block on accounting, caps, compact projections and "never a recipe on a Zone-2 or Zone-3 day" fell out by accident, while the rest of the spec kept pointing at it. It is back, with the completion limit of today (2,500 tokens). |
| Consistency check (23-12-26) | The settings table names six settings that the text already used. D-46 and D-42 are approved; the host is one more, not the third; the ledger is Step O's `llm_buckets.sqlite3`. |
| Deep check (24-12-26) | (f): the block at `T = 730` is 10, not 9 (730 to the power 1/3 is 9.004, rounded up); the cap of 10 holds. The newest models are now Sonnet 5.6 and Opus 5.6; names and prices in (g) stay `[PLAN VERIFY]`. |
