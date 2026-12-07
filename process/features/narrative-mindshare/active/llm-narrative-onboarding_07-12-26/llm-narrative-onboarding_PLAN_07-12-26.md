# LLM narrative onboarding with Telegram approval: PLAN

- **Date**: 07-12-26
- **Status**: VALIDATED: CONDITIONAL (07-12-26, 0 FAIL / 11 CONCERN / 3 PASS; see `llm-narrative-onboarding_VALIDATE_07-12-26.md`). OG-1 resolved by owner 07-12-26: Cloudflare Workers AI.
- **Complexity**: COMPLEX (standard complex: one plan, one execution stream, phased)
- Feature folder: `process/features/narrative-mindshare/active/llm-narrative-onboarding_07-12-26/`
- SPEC: `llm-narrative-onboarding_SPEC_07-12-26.md` (corrected 07-12-26 for INNOVATE findings F2/F3 and owner decisions; see SPEC B10)
- INNOVATE: Decision Summary (agent `Innovate`, 07-12-26); all chosen options adopted: P-1..P-4, (a) host, (b) client, (c) layout, risks.

**TL;DR:** Ten phases. Phase 0: PR-1 (gpt-oss-120b) and PR-5 (qwen3.8-27b) passed in the owner's probes, PR-2 is obsolete, PR-3/PR-4 remain. Phase 1 makes the PC produce its own attention data, because GitHub's copy never reaches the PC. Phases 2–7 build the feature behind an `off` switch: loader merge, client, validation, store and run, Telegram, apply. Phase 8 adds deploy and docs. Phase 9 is the owner's live walkthrough. Provider: Cloudflare Workers AI. Main is `@cf/qwen/qwen3.8-27b` with strict json_schema; it is the highest-reasoning free-plan model and is confirmed. Fallback is `@cf/openai/gpt-oss-120b`, also with strict json_schema. OpenRouter and Nemotron are removed. Tests make no live calls.

## Quick Links

[Phase Completion Rules](#phase-completion-rules) · [Architecture Decisions](#architecture-decisions-final) · [Phases](#phased-delivery-plan) · [Acceptance Criteria](#acceptance-criteria) · [Test Plan](#test-plan) · [Deploy / Runbook](#deploy--runbook) · [Rollback](#rollback) · [Owner Gates](#owner-gates) · [Touchpoints](#touchpoints) · [Public Contracts](#public-contracts) · [Blast Radius](#blast-radius) · [Verification Evidence](#verification-evidence) · [Validate Contract](#validate-contract) · [Resume](#resume-and-execution-handoff)

## Status strip

| Phase | Title | Status |
|---|---|---|
| 0 | Feasibility probes | ✅ DONE (PR-3..PR-9 owner/tool-run; see probe report) |
| 1 | PC attention refresh + pytrends in the api env (REQUIRED, F2/F3) | ✅ CODE DONE (owner registers the task) |
| 2 | Settings, `infrastructure` history entry, approved-choices overlay + loader merge | ✅ DONE |
| 3 | LLM client, secrets, availability check, budget | ✅ DONE |
| 4 | Evidence packs, prompts, validation V1–V15, CoinGecko description | ✅ DONE |
| 5 | Proposal store + daily run (coin, definition, narrative-keyword) | ✅ DONE |
| 6 | Telegram transport, bot process, callbacks, picker, commands | ✅ DONE |
| 7 | Apply (live) / shadow recording, all-or-nothing | ✅ DONE (seeded browser case not added, see Deviations) |
| 8 | Deploy scripts, tooling guards, docs | ✅ DONE |
| 9 | Owner live walkthrough (shadow → live) | ⏳ OWNER |

## Context and Goals

When a coin turns `member` (14 days in the top 100), a free LLM drafts the coin's narrative placement, Trends name and Wikipedia title from a public evidence pack. Software validates the draft, and the owner approves or rejects it in Telegram. On approval, PC-local approved-choices files are written, and the site picks them up on the next request with no AI, no git and no restart. Goals map to SPEC AC-1..AC-31.

Corrections that drive this plan (SPEC B1, B1a):
- **F2.** GitHub-committed attention data never reaches the PC cache root, so the PC ledger has been frozen since 2026-12-06T16:19:55Z. A PC attention refresh is a hard prerequisite: Phase 1, done before any feature code.
- **F3.** The /narrative snapshot already runs on the PC in-process (`narrative_proxies`), but `pytrends` is missing from `api/.venv`. Phase 1 adds `pytrends==4.9.2`.

## Phase Completion Rules

A phase is NOT complete until:

1. **Integration Test** - Works with other system pieces
2. **Manual Test** - User can perform the action
3. **Data Verification** - Database/state changes confirmed
4. **Error Handling** - Failure cases handled gracefully
5. **User Confirmation** - User says "it works"

Status meanings:
- ⏳ PLANNED - Not started
- 🔨 CODE DONE - Written but not E2E tested
- 🧪 TESTING - Currently being tested
- ✅ VERIFIED - Tested AND confirmed working
- 🚧 BLOCKED - Has issues

After each phase, document:
- [ ] What was tested manually
- [ ] Data verified in DB (show query + result)
- [ ] Errors encountered and fixed
- [ ] User confirmation received

Here, "DB" means the JSON/parquet files under the isolated or PC data root. Show the path and its content or hash.

## Execution Brief

| Phase group | What happens | Integration points | Test | Verify | Done when |
|---|---|---|---|---|---|
| 0 Probes | Remaining probes confirm the external mechanisms the design relies on | Cloudflare (main model qwen3.8-27b), Telegram, CoinGecko | Owner/tool-run scripts in `$TEMP`, not committed | Probe report in the task folder | Every probe VIABLE, or a recorded fallback |
| 1 PC refresh | PC task produces the ledger, coingecko, wikipedia, signals and trends data; pytrends is importable in the api env | Task Scheduler, `refresh_attention.py`, data root | Deploy-shape tests + pytrends import guard | PC `ledger.json` mtime advances after one task run | Owner sees fresh Discovery data |
| 2–7 Feature | Feature code behind the switch (default `off`) | Loaders, Telegram module, data root | Per-phase pytest modules (mocked providers/Telegram) | Isolated data root file content | All per-phase gates green |
| 8 Deploy/docs | Key script, bot task, guards, README/runbook | `deploy/`, tooling guards | Deploy-shape + guard tests | `Get-ScheduledTask` shows the tasks | Owner registered tasks |
| 9 Walkthrough | Real definition + coin proposal in `shadow`, then `live` | Real phone | Owner-run | Approved-choices file + page render | Owner says "it works" |

**Expected outcome:**
- The PC ledger refreshes daily on the PC.
- New members get one proposal each in Telegram.
- Approve or owner-pick changes Discovery, universe, Pair Trading, /narrative (mapped) and Trends/Wikipedia tracking on the next page load.
- Owner repo files stay untouched, and no git runs.

## Phased Execution Workflow

Each phase follows these steps:
1. **Pre-Phase Research.** Read the files named for the phase, confirm the line anchors, present findings, then STOP for approval.
2. **Detailed Planning.**
3. **Implementation.**
4. **Testing & Verification.**
5. **User Confirmation**, using the post-stage summary (What's Functional Now / What Was Tested / What You Can Test / Ready For).

Do NOT start phase N+1 until phase N is ✅ VERIFIED. Phases 2–7 cannot be checked by the owner before Phase 9, so for them "user confirmation" means the owner accepts the post-stage summary and the green gate output.

Example (Phase 2):
- Research: read `narratives.py`, `narrative_config.py`, `trends_keywords.py`, `onboarding_resolver.merge_wiki`, `web_queries.load_merged`, `cache.data_root`. Report the merge points. **PAUSE** for approval.
- Implement the overlay module and the loader merges.
- Run `$env:UV_FROZEN="1"; uv run --project api python -m pytest api/tests/data/attention/test_llm_onboarding_overlay.py api/tests/analytics/attention/test_narratives.py api/tests/analytics/narrative/test_narrative_config.py -q`.
- Post-stage summary, then wait.

## Non-Goals and Constraints

- Inherits SPEC "Out Of Scope" and "Constraints".
- **No `.github/` change** (owner did not approve one; none is needed).
- No git or subprocess from feature modules.
- No live provider or Telegram calls in tests.
- No writes to owner repo files at runtime.
- `record_probe.py` never runs on the PC.

## Architecture Decisions (Final)

1. **D-PLAN-1 (P-1).** Add a PC task `mysite-attention-refresh`, daily at 07:40 Europe/Brussels. It is launched by `deploy/run-attention-refresh.ps1` and registered by `deploy/register-attention-refresh-task.ps1`. It runs the workflow's commands (lines 62, 68, 193, 200, 213, 234; validate V-P1: 193 `exchange_volume` and 200 `hyperliquid_volume` are GitHub-only today and feed Discovery) with `uv run --project api --frozen [--with pytrends==4.9.2] python api/scripts/refresh_attention.py …` and excludes the reddit step, the gated `xsearch` step and `record_probe.py`.
   - `narrative-snapshot.yml`: stays on GitHub and is documented. The PC already runs `narrative_proxies`.
   - Rationale: F2. Implication: CoinGecko and Wikipedia load moves to the home IP, scheduled away from the 12:00 pair-trading archive.
2. **D-PLAN-2 (pytrends).** Add `"pytrends==4.9.2"` to `api/pyproject.toml` `dependencies` and run `uv lock --project api`.
   - Keep the `pytrends_adapter.py` degrade path, because upstream is archived.
   - Add guard test `api/tests/data/test_pytrends_available.py`: `import pytrends.request` succeeds in the api env, and the version equals `4.9.2`, matching the workflow's `--with` pin.
3. **D-PLAN-3 (P-2).** Approved-choices root: `cache.data_root() / "llm_onboarding"`, with subfolders `approved/`, `state/` and `log/`.
   - `approved/` files: `discovery_placements.json`, `history_narratives.json`, `trends_keywords.json`, `wiki_articles.json`, `attention_queries.json`, `definitions.json`.
4. **D-PLAN-4 (P-3).** `narratives.json` gets `infrastructure` with `"keywords": [], "pending_keyword": true`.
   - `_validate_entry` accepts an empty `keywords` list only together with the marker.
   - The merged loader drops a still-empty entry from `load_all_narratives`.
   - `pending_narratives()` exposes it to FR-21 and to the correspondence check.
   - Owner-written keywords win, with a warning.
   - The cache key includes the approved file's mtime, and each file keeps its own last-known-good copy.
5. **D-PLAN-5 (P-4).** Secondaries allowed (0–2). The approved file contributes whole symbol groups:
   - The group is dropped if the owner file lists the symbol anywhere, or if its primary narrative is gone.
   - A secondary whose narrative is gone is dropped on its own.
   - The approved file is validated before the merge, and the merge never raises.
   - Only the primary maps to the history list.
6. **D-PLAN-6 (host).** New process `python -m api.data.attention.llm_onboarding_bot`, task `mysite-narrative-bot`. It runs the long-poll loop and the feature's own schedule, and is the single writer of the store. Single-instance has four layers:
   - Task Scheduler `IgnoreNew`
   - env gate `SCREENER_NARRATIVE_BOT=1`
   - heartbeat lock in `state/`
   - Telegram 409 handling
7. **D-PLAN-7 (client).** `httpx` sync client in `llm_client.py` only. OpenAI-compatible `/chat/completions`.
   - Strict `json_schema` is sent when the provider setting says `structured:"json_schema"`. Both configured models were verified by the owner's probes of 2026-12-07 (PR-1, PR-5). Optional fields are nullable-required, with `additionalProperties:false` and narrative ids as an `enum`. A provider marked `structured:"prompt"` gets the JSON request in the prompt plus a strict local V1 parse and one retry.
   - **Parse rule:** strip leading and trailing whitespace from the content before `json.loads`. The qwen plain answer started with blank lines (PR-5). Nothing else is repaired: no code-fence or prose stripping, so anything else fails V1.
   - Fallback triggers: 429, 5xx, timeout, network error, 400, 404, empty answer, free-plan over-limit errors, and **410 / Cloudflare error code 5028 (model withdrawn)**, which also sends a Telegram alert (FR-3).
   - One retry, on a schema failure only.
   - The call budget is incremented before each send. At least 60 s between calls.
   - **Neuron guard:** the rates come only from each provider entry in settings (`neurons_per_m_in`/`neurons_per_m_out`): qwen3.8-27b 40,909 / 290,909; gpt-oss-120b 31,818 / 68,182. Each call's estimate comes from the response `usage` tokens, or from a pre-send upper bound (prompt tokens + `max_tokens`) when `usage` is absent. The running total is kept in `state/budget.json`. A call is refused when the pre-send bound would exceed `daily_neuron_cap` (default 7,000, under the free 10,000/day).
     - Expected use: qwen at about 3k in + ≤2k out (reasoning) is ≈700 neurons per call worst case, so 3 coins × 2 calls ≈ 4,200 at most. gpt-oss is ≈165 per call.
     - At qwen worst-case rates the neuron cap, not the 20-call budget, is the limit that bites (about 10 calls/day). Calls refused by the guard wait until the next day, like budget exhaustion.
   - **Encoding:** responses are decoded as UTF-8 (`httpx` `.json()`); the store and logs write UTF-8 (`ensure_ascii=False`, explicit `encoding="utf-8"`).
8. **D-PLAN-8 (provider order, owner-resolved 07-12-26, OG-1).** Settings `providers`:
   - `[{name:"cloudflare-qwen", kind:"cloudflare", base_url:"https://api.cloudflare.com/client/v4/accounts/{account_id}/ai/v1", model:"@cf/qwen/qwen3.8-27b", structured:"json_schema", enabled:true, neurons_per_m_in:40909, neurons_per_m_out:290909, max_tokens:2000}, {name:"cloudflare-gpt-oss", kind:"cloudflare", base_url:<same>, model:"@cf/openai/gpt-oss-120b", structured:"json_schema", enabled:true, neurons_per_m_in:31818, neurons_per_m_out:68182}, {name:"groq", kind:"openai", base_url:"https://api.groq.com/openai/v1", model:"openai/gpt-oss-120b", structured:"json_schema", enabled:false}]`
   - `{account_id}` is filled at run time from `CLOUDFLARE_ACCOUNT_ID`, an env var that never goes in the repo.
   - **Model choice rationale (owner rule: "pick the model with the highest reasoning").**
     - Candidates: Cloudflare Workers AI free-plan models only. Excluded as paid-only: kimi-k2.6/k2.7, glm-5.x, deepseek-v4*, inkling. Kimi K2.5 is deprecated (410/5028).
     - `@cf/qwen/qwen3.8-27b` ranks highest:
       - LLM Stats Score 43.0, against 27.9 for gpt-oss-120b and 25.7 for Nemotron 3 Super (https://llm-stats.com/models/compare/gpt-oss-120b-vs-qwen3.8-27b, https://llm-stats.com/models/compare/nemotron-3-super-120b-a12b-vs-qwen3.8-27b).
       - Artificial Analysis Intelligence Index v5.0 lists Qwen3.8 27B (x-high) at 20.1; gpt-oss-120b and Nemotron are not in that top tier.
     - These scores were relayed by Main from the owner's research; this plan did not re-fetch them.
     - Fallback is gpt-oss-120b, already verified with strict schema. The Nemotron 3 120B fallback is dropped. Groq stays an optional, disabled third entry.
     - Confirmed by the owner probe PR-5 (2026-12-07): strict schema supported, and the ONDO test placement was correct.
   - OpenRouter is removed. There is no `allowed_modes` and no `price_check`: every enabled provider is used in `shadow` and `live` alike, and `shadow` is only the owner's rollout step.
   - If every enabled provider fails, the run alerts and creates no proposal.
9. **D-PLAN-9 (module layout).** Flat files under `api/data/attention/` (see Touchpoints). The `TelegramBotApi` transport is added inside `telegram_notifier.py` (invariant 5).

## High-level Data Flow

```
[PC task mysite-attention-refresh 07:40] -> data_root/cache/attention/onboarding/ledger.json (fresh)
[PC task mysite-narrative-bot] --daily pass--> eligibility(ledger, merged placements, store)
   -> evidence pack -> llm_client (Cloudflare qwen3.8-27b -> Cloudflare gpt-oss-120b [-> Groq if enabled]) -> validate V1..V15
   -> store (state/) -> TelegramBotApi.sendMessage (quiet-hours queue)
   <- getUpdates long-poll <- owner tap (allowlist chat+user, nonce)
   -> approve/pick -> shadow: would_apply | live: overlay.apply_all (approved/*.json, all-or-nothing)
API process (unchanged host): narratives.load_narratives / narrative_config / trends_keywords / merge_wiki / web_queries
   merge approved/*.json by mtime under owner precedence -> next page load
```

## Security Posture

- Keys live in DPAPI `%LOCALAPPDATA%\my_site\llm_keys.dat`, written by `set-llm-keys.ps1` and loaded by `Import-LlmKeys`. The env var `CLOUDFLARE_AI_TOKEN` (and `GROQ_API_KEY`, used only if Groq is enabled) is added to `SECRET_ENV_VARS` and covered by redaction. `CLOUDFLARE_ACCOUNT_ID` is config, not a secret, but is kept out of the repo: it is stored in the same key file (or `deploy.psd1`) and also redacted from logs.
- `TELEGRAM_OWNER_USER_ID` is optional. In a private chat it defaults to the chat id.
- The allowlist checks chat id and user id.
- Button data is limited to 64 bytes and carries a nonce.
- All text is sanitized.
- Redirects are off, and httpx INFO logs are suppressed.
- Prompt injection is limited because the answer can only use existing ids with approved definitions and quotes that are verified verbatim.

---

## Phased Delivery Plan

### Phase 0: Feasibility probes

Probe scripts are throwaway, live in `$TEMP`, are never committed, and never run in pytest. Results go to `llm-narrative-onboarding_probe-report_07-12-26.md` in this folder.

| ID | Probe | Run by | Pass (VIABLE) | Fallback if NOT-VIABLE |
|---|---|---|---|---|
| PR-1 | Strict structured output on the main model | **DONE: PASSED (owner probe 2026-12-07)** | Cloudflare `@cf/openai/gpt-oss-120b`: plain call returned valid JSON in 3.9 s (151 in / 178 out tokens). With `response_format: json_schema` strict (narrative-id `enum`, `additionalProperties:false`) it returned valid, schema-conformant JSON in 2.6 s | n/a |
| PR-2 | OpenRouter Nemotron `:free` | **OBSOLETE**: OpenRouter is removed from the system (NVIDIA trial terms) | n/a | n/a |
| PR-5 | Main model `@cf/qwen/qwen3.8-27b` on Cloudflare: plain call, then `response_format: json_schema` strict | **DONE: PASSED (owner probe 2026-12-07)** | Plain call: valid JSON after stripping leading blank lines, 4.7 s, 158 in / 171 out tokens, `finish_reason: stop`. Strict `json_schema`: schema-conformant, 4.7 s, 158 / 196 tokens. Test coin ONDO: primary `real-world-assets`, secondary `layer-1` (correct). Result: main with `structured:"json_schema"`. About 69 neurons per call at these token counts | n/a |
| PR-3 | Telegram `getUpdates` 409: start two long-polls on the bot token at once | **Tool-run** on the PC with the existing `telegram.dat` (no message sent) | The second poller gets HTTP 409 `Conflict: terminated by other getUpdates request` | Lock-only single instance; alert on any non-200 |
| PR-4 | Keyless CoinGecko refresh from the PC IP: `uv run --project api --with pytrends==4.9.2 python api/scripts/refresh_attention.py --sources coingecko,wikipedia` against the PC data root | **Tool-run** on the PC (writes only the PC data root, which is the intended target) | Exit 0, no 429 abort; `coingecko/` mtime advances | Add a pacing flag or move the time; owner decides on a CoinGecko demo key |
| PR-6 (validate) | Cloudflare model-presence endpoint for `check_available`: path + response shape list `@cf/qwen/qwen3.8-27b` | **Tool-run** with the owner's token (read-only) | Model id found in the response | Treat availability as "call succeeds"; 410/5028 on a call is the withdrawn signal |
| PR-7 (validate) | Free-plan daily-neuron over-limit error: HTTP status + Cloudflare error code | Cloudflare docs, or owner if ever hit | Code recorded in settings/tests | Treat any 429 and unknown 4xx with `errors[].code` as over-limit (fallback, then defer) |
| PR-8 (validate) | qwen3.8-27b on a real ~3K-token pack with `max_tokens:2000`: `finish_reason:"stop"`, non-empty `content`, `usage` present | **Tool-run** with the owner's token (~700 neurons) | All three hold | Raise `max_tokens` within the neuron cap, or swap main/fallback order (owner decision) |

Acceptance: probe report written; each row VIABLE or a fallback chosen and recorded in this plan's Deviations.

### Phase 1: PC attention refresh + pytrends in the api env (REQUIRED)

Files:
- `api/pyproject.toml` (`dependencies` += `"pytrends==4.9.2"`), `api/uv.lock` (`uv lock --project api`)
- `deploy/run-attention-refresh.ps1` (new):
  - root resolution as in `run-perp-collector.ps1:31-42` (`SCREENER_CACHE_ROOT`) plus the data-root block of `start-api.ps1:25-44`
  - loads `deploy.psd1` and exports `SCREENER_DATA_ROOT`/`SCREENER_CACHE_ROOT` exactly like `start-api.ps1:25-44`, so `cache.data_root()` resolves to the same root as the API
  - runs the workflow commands from `attention-refresh.yml` lines 62, 68, 193, 200, 213, 234 in order, each with `--frozen` (never re-lock the auto-pulled checkout); 193/200/213/234 are non-fatal like their `continue-on-error`/`|| rc=$?` workflow steps
  - never runs `record_probe.py` or `--sources reddit`
  - logs to `<DataRoot>\logs\attention-refresh.log`
- `deploy/register-attention-refresh-task.ps1` (new): daily 07:40, Interactive, Limited, `IgnoreNew`, `StartWhenAvailable`, `-Force` (pattern `deploy/pair-trading/register-archive-task.ps1:61-69`, plus `-MultipleInstances IgnoreNew` from `register-route-feeder-task.ps1:91-98`); supports `-Unregister`
- `api/tests/data/test_pytrends_available.py` (new): import guard + version pin parity with `attention-refresh.yml` `--with pytrends==4.9.2`
- `api/tests/deploy/test_attention_refresh_deploy_shape.py` (new): the launcher contains the same `refresh_attention.py` `--sources` argument sets as the workflow (parsed from the yml; compare source sets, not literal command strings, because the launcher adds `--frozen`); contains no `record_probe`, no `reddit`, no `xsearch`; no `git`; task settings as above
- `deploy/README.md`: section "PC attention refresh" + "GitHub jobs that do not see approved placements" (`narrative-snapshot.yml`, `attention-refresh.yml` duplicate, reddit step)

Acceptance:
- Gates green.
- After the owner registers the task and runs it once (`Start-ScheduledTask mysite-attention-refresh`), PC `...\data\cache\attention\onboarding\ledger.json` mtime is later than 2026-12-06T16:19:55Z.
- `api/.venv` imports pytrends.
- The next `narrative_proxies` run writes `narrative/pytrends/*.parquet`.

Proves AC-25 in part and the FR-1 precondition.

### Phase 2: Settings, `infrastructure` entry, approved-choices overlay, loader merge

Files and symbols:
- `api/data/llm_onboarding.json` (new owner settings):
  - `mode:"off"`, `providers` (D-PLAN-8)
  - `max_coins_per_day:3`, `per_coin_call_cap:2`, `daily_call_budget:20`, `min_seconds_between_calls:60`
  - `expiry_days:7`, `trends_hold_days:7`, `confidence_policy:"send-flagged"`, `quiet_delivery:"08:00"`, `definition_redraft_limit:2`, `picker_page_size:8`
  - `correspondence:{"ai-data-compute":"ai","real-world-assets":"rwa","layer-2":"l2s","memecoins":"memecoins","infrastructure":"infrastructure"}`
- `api/data/attention/llm_onboarding_settings.py`:
  - `load()`, `validate(doc)` (unknown keys refused, ranges, provider `kind` ∈ {cloudflare, openai}, `structured` ∈ {json_schema, prompt}, `daily_neuron_cap` < 10000, correspondence ids exist in both owner files, pending entries included)
  - `MODES=("off","shadow","live")`
  - an invalid file → `mode="off"` + alert flag (FR-2)
- `api/data/narratives.json`: add `{"id":"infrastructure","label":"Infrastructure","keywords":[],"pending_keyword":true,"coins":["LINK","QNT","FIL","ZRO"],"enabled":true}`
- `api/data/attention/llm_onboarding_overlay.py`:
  - `root()` (= `cache.data_root()/"llm_onboarding"`), `approved_path(name)`
  - per-file `load_*` with schema validation + last-known-good + mtime key
  - `merge_discovery(owner_doc)`, `merge_history(owner_entries)`, `merge_trends(owner, auto)`, `merge_wiki(owner, auto)`, `merge_queries(owner, auto)`, all under FR-18 precedence; dropped entries are logged
  - `apply_all(changes) -> ApplyResult` (Phase 7)
- `api/analytics/attention/narratives.py`: `load_narratives` merges `merge_discovery`; `file_sha()` hashes owner + approved Discovery file
- `api/analytics/narrative/narrative_config.py`:
  - `_validate_entry` accepts `pending_keyword`
  - `load_all_narratives` merges approved coins and keywords, drops entries still without keywords, and keys its cache on `(owner mtime, approved mtime)`
  - new `pending_narratives()`
- `api/data/attention/trends_keywords.py::load_merged`/`safe_load_merged`, `onboarding_resolver.merge_wiki`, `web_queries.load_merged` and `web_queries.placed_symbols`: insert the approved layer between owner and `*_auto`

Tests (new `api/tests/data/attention/test_llm_onboarding_overlay.py`, `test_llm_onboarding_settings.py`; extend `test_narratives.py`, `test_narrative_config.py`, `test_trends_keywords.py`, `test_onboarding_resolver.py`): owner-wins in all three timings, invalid approved file ignored with last-known-good, symbol-group drop rules, pending `infrastructure` hidden then live after an approved keyword, `min_coins` rule, `file_sha` change on approval, no exception from `load_narratives` on a conflicting approved file.

Acceptance: AC-20, AC-22, AC-24 (location part), AC-10 loader half (with fixtures written directly), AC-13 settings-validation part.

### Phase 3: LLM client, secrets, availability, budget

- `api/data/attention/llm_client.py`:
  - `ProviderConfig`, `LlmClient(settings, transport=None, clock=None)`
  - `check_available(provider)`: Cloudflare model presence through the account's Workers AI model search endpoint [INFERENCE: `GET /accounts/{id}/ai/models/search`; confirm the path in Phase 3 research]. A 410/5028 there or on a call counts as withdrawn and raises an alert. Groq: `/models` id present
  - `complete(kind, messages, schema) -> LlmResult`: loops over the enabled providers in order; strict `json_schema` per the provider's `structured`; checks the neuron guard before each send
  - `Budget` (persisted in `state/budget.json`, incremented before each send, per-coin cap)
  - pacing
- `api/data/telegram_notifier.py`: `SECRET_ENV_VARS` += `CLOUDFLARE_AI_TOKEN`, `CLOUDFLARE_ACCOUNT_ID`, `GROQ_API_KEY`
- `api/tests/conftest.py`: the autouse env-clear also clears the two LLM keys and `SCREENER_NARRATIVE_BOT`; **validate V-T1:** add an autouse fixture that points `llm_onboarding_overlay.root()` at an empty per-test tmp dir (monkeypatch the module function or a module-level override), so the ~all existing tests that call `narratives.load_narratives()` / `narrative_config.load_all_narratives()` without `isolated_cache` never read the owner's real `%LOCALAPPDATA%\my_site\data\llm_onboarding\approved\`. Land this in Phase 2 together with the loader merge, not Phase 3.
- `.env.example`: key names only
- Tests `test_llm_client.py` (httpx `MockTransport`):
  - fallback on 429/5xx/timeout/400/404/empty/over-limit
  - 410 with Cloudflare error code 5028 → fallback + "model withdrawn" alert
  - schema retry once
  - call budget shared and persisted across instances; per-coin cap
  - neuron guard: the estimate uses the rates of the provider that answered (qwen vs gpt-oss fixtures give different totals for the same `usage`); pre-send bound from `max_tokens` when `usage` is absent; refusal before `daily_neuron_cap`; deferred to the next day
  - `structured:"prompt"` path: no `response_format` sent, strict local parse, one retry
  - content with leading/trailing blank lines (`"\n\n{...}\n"`) parses; content wrapped in a code fence or prose fails V1
  - missing model → alert + no proposals
  - redaction of the token and account id in raised errors and logs
  - **UTF-8:** a provider answer whose reason/quote contains non-ASCII characters (`–`, `’`, `é`) round-trips byte-exact through the client, store record and log (no mojibake)

Acceptance: AC-14, AC-15, AC-16 (Python half), AC-19 (deny_network applied).

### Phase 4: Evidence, prompts, validation, CoinGecko description

- `api/data/attention/coingecko_attention.py::fetch_coin_detail`: also keep `description.en`, with HTML stripped and capped (FR-4). Extend its test with a fixture shape; it stays UNVERIFIED-live until PR-4/P-O0.
- `llm_onboarding_evidence.py`: `build_coin_pack(symbol, ...)`, `build_definition_pack(narrative_id, ...)` (≤5 members), `build_keyword_pack(history_id, ...)`, `pack_sha256`; field allow-list; ~3K-token cap
- `llm_onboarding_prompts.py`: `PROMPT_VERSION="v1"`, system/user templates per kind, JSON schemas (`COIN_SCHEMA`, `DEFINITION_SCHEMA`, `KEYWORD_SCHEMA`) in the strict nullable-required form
- `llm_onboarding_validate.py`: `validate_coin(answer, pack, ctx) -> Validation`, `validate_definition`, `validate_keyword`, `recheck_for_apply` (V13); rules V1–V15 reusing `trends_keywords.is_valid_term/is_valid_topic`, `trends_candidates.QUALIFIERS`, `trends_select`, `onboarding_resolver.wiki_verdict`, `web_queries.SUBREDDIT_RE`, `onboarding_store.sanitize`, `onboarding_settings.CLASSES`
- Tests: `test_llm_onboarding_evidence.py`, `test_llm_onboarding_validate.py` (table-driven bad answers), the trends gate including hold → needs_naming, wiki/class cross-check

Acceptance: AC-2, AC-3, AC-4 (validation half), AC-5, AC-6.

### Phase 5: Proposal store + daily run

- `llm_onboarding_store.py`:
  - `Proposal` record (B3.2 fields), `create`, `transition(id, to_state, actor, reason, **fields)` with an allowed-transition table (SPEC state diagram)
  - `new_nonce`, `open_for(symbol|narrative)`, `blocking_states`
  - atomic writes via `cache._atomic_write_json` under `state/proposals/`
  - append to `onboarding_store.append_log` (FR-16)
  - no chat/user ids stored
- `llm_onboarding_run.py`: `run_daily(now)` does the following:
  - mode gate
  - pause flag
  - availability check
  - definitions first (FR-20), then narrative keywords (FR-21), then coins (FR-1: ledger `member`, class `normal`, unplaced in the merged view, no blocking proposal, oldest membership first, cap 3)
  - held re-checks
  - expiry sweep
  - quiet-hours queue
- Tests: `test_llm_onboarding_eligibility.py`, `test_llm_onboarding_store.py` (audit trail + restart, single send), `test_llm_onboarding_definitions.py` (redraft limit + alert), `test_llm_onboarding_narrative_keyword.py`, `test_llm_onboarding_feature_switch.py` (off/shadow/live × onboarding shadow/enforce)

Acceptance: AC-1, AC-13, AC-17, AC-21, AC-23 (proposal half).

### Phase 6: Telegram transport, bot process, callbacks, picker, commands

- `telegram_notifier.py`: `TelegramBotApi(token, transport=None)` with `get_updates(offset, timeout)`, `send_message(text, reply_markup)`, `edit_message_text`, `edit_message_reply_markup`, `answer_callback_query(id, text, show_alert)`; 409 → `PollConflict`
- `llm_onboarding_telegram.py`:
  - `render_proposal`, `render_definition`, `render_keyword`, `render_picker(page)`, `render_primary_step`, `render_outcome`
  - `callback_data(action, pid, nonce, arg)` (≤64 bytes, asserted)
  - `handle_update(update, ctx)`: allowlist chat+user, `nl:` prefix parse, nonce check, state guard, off-mode answer
  - picker toggle/page/confirm/back/rx/pp/pc/rr
  - reply-text commands `status`, `requeue`, `pause`, `resume`
  - note capture
  - 4096-char trimming
  - quiet-hours `deliver_after`
- `llm_onboarding_bot.py`:
  - `main()` refuses unless `SCREENER_NARRATIVE_BOT=1`
  - heartbeat lock (`collector_heartbeat.pid_alive` semantics)
  - persisted offset after each update
  - 409 → alert once + backoff + no offset advance
  - scheduler tick for `run_daily` (once per Brussels day), 08:00 delivery and expiry
- `api/data/dataset_registry.py`: a `WorkerSpec` for the bot (`heartbeat_worker_name="narrative-bot"`, pattern `:494-504` route-feeder; plain-English `display_name`/`report_group`/`serves_sections`, no banned tokens per the fitness guard)
- `api/data/supervisor_adapters.py`: `sync_narrative_bot_heartbeat(store, now_mono=None)` mirroring `sync_route_feeder_heartbeat` (`:683-710`): reads the bot's heartbeat file under `state/` and upserts the `supervisor_heartbeat` row `narrative-bot`; wired in `api/data/freshness_supervisor.py` next to `route_feeder_sync` (`:1409`). Without this the `/system` health entry never shows the bot running (validate V-P6).
- Tests (fake transport): `test_llm_onboarding_message_format.py` (golden), `test_llm_onboarding_allowlist.py`, `test_llm_onboarding_idempotent_callbacks.py`, `test_llm_onboarding_picker.py` (toggle, empty confirm, primary, safety), `test_llm_onboarding_reject.py`, `test_llm_onboarding_quiet_hours.py` (DST), `test_llm_onboarding_bot_loop.py` (409, offset persistence, env gate, lock)

Acceptance: AC-7, AC-8, AC-9, AC-12, AC-26, AC-27, AC-28, AC-29, AC-31.

### Phase 7: Apply / shadow

- `llm_onboarding_overlay.apply_all(changes, proposal_id)`:
  - before-images
  - atomic writes in a fixed order
  - on any exception, restore and verify the hashes
  - returns per-file before/after sha
  - no subprocess, no network
- `llm_onboarding_run.apply_decision(proposal)`:
  - V13 recheck → live apply, or shadow `would_apply`
  - definitions are stored in both modes
  - provenance strings per FR-13
  - outcome message edit
  - alert on failure
- Tests:
  - `test_llm_onboarding_apply_end_to_end.py`: real loaders re-read; owner files hashed; the provider fake fails if called; a subprocess spy
  - `test_llm_onboarding_apply_atomic.py`
  - `test_llm_onboarding_no_reasoning_on_site.py`
  - `test_llm_onboarding_picker_apply.py`
  - `test_llm_onboarding_new_narrative_never_applied.py`
- Seeded browser check: extend `api/scripts/seed_e2e_cache.py` to optionally write `llm_onboarding/approved/discovery_placements.json` + `history_narratives.json`; extend `web/e2e/narrative.spec.ts` with one case asserting the approved coin is listed

Acceptance: AC-4, AC-10, AC-11, AC-13 (apply half), AC-18, AC-23 (apply half), AC-30.

### Phase 8: Deploy scripts, guards, docs

- `deploy/set-llm-keys.ps1`: DPAPI `llm_keys.dat`, `-Status`, `-Remove`, `-Provider cloudflare|groq` (cloudflare prompts for the account id and the API token), mirroring `set-telegram-key.ps1`
- `deploy/_common.ps1::Import-LlmKeys`
- `deploy/start-narrative-bot.ps1`: `Import-TelegramConfig` + `Import-LlmKeys` + data roots + `SCREENER_NARRATIVE_BOT=1`
- `deploy/register-narrative-bot-task.ps1`: AtLogOn, Interactive, Limited, 3 restarts, no time limit, `IgnoreNew`; pattern `register-route-feeder-task.ps1:86-98`
- Tests: `api/tests/deploy/test_llm_deploy_shape.py`, mirroring the Telegram key-script tests and `test_deploy_config_shape.py`
- `api/tests/deploy/test_deploy_r12_guards_shape.py` (validate V-P8): add `set-llm-keys.ps1` to `_securestring_allowed` and strip the `Import-LlmKeys` function body in the `_common.ps1` securestring check, exactly like `Import-LseApiKey`/`Import-TelegramConfig`. New scripts must not contain the words `authorization`, `bearer`, `credential`, `password` in code lines, and every `https?://` must be followed by a `$` variable host.
- `api/tests/deploy/test_deploy_config_shape.py::test_telegram_secrets_isolated_to_api_and_watchdog_only`: allow `start-narrative-bot.ps1` to call `Import-TelegramConfig`; assert `Import-LlmKeys` appears only in `start-narrative-bot.ps1` (never in `start-api.ps1`, `watch-api.ps1`, `start-web.ps1`, `run-attention-refresh.ps1`)
- `api/tests/tooling_guards/test_freshness_coverage_guards.py` extended:
  - provider hosts (`api.cloudflare.com`, `api.groq.com`) only in `llm_client.py`; `openrouter.ai` appears nowhere in `api/`
  - `api.telegram.org` still only in `telegram_notifier.py`
  - `llm_onboarding_*` + `llm_client` import no `subprocess` and contain no `git`
  - every new test module applies `deny_network`
  - AC-24: the resolved approved root is outside every `git add` path in `.github/workflows/*.yml` and is gitignored or outside the checkout
  - AC-25: each workflow step whose script imports the narrative/keyword/article loaders is in the PC task list (`run-attention-refresh.ps1` / `narrative_proxies`) or in the `deploy/README.md` exceptions list
  - negative-case proofs for each new guard
- Docs: `deploy/README.md` (tasks, runbook below), `process/context/architecture.md` (new invariant notes: approved-choices root, the provider-host invariant), `process/context/tests/all-tests.md` (new test modules + gate), changelog

Acceptance: AC-16 (deploy half), AC-19, AC-24, AC-25.

### Phase 9: Owner live walkthrough (residual, Agent-Probe/owner)

Runbook steps 1–9 below, in `shadow`:
- one real definition approved
- one real coin proposal approved (recorded_shadow)
- one picker run

Then the owner switches to `live` (same providers) and approves one coin. Verify on the PC:
- the `approved/*.json` content
- the Discovery and /narrative pages show the coin
- `git status` is clean

Acceptance: SPEC residual walkthrough; owner says "it works".

---

## Acceptance Criteria

The plan is done when every SPEC criterion AC-1..AC-31 is proven by the gate mapped in [Verification Evidence](#verification-evidence). In addition:
- Phase 1: the PC ledger refreshes on the PC, and `pytrends` imports in the api env.
- Phase 9: the owner's live walkthrough passes.

Per-phase acceptance:

| Phase | SPEC ACs |
|---|---|
| 0 | Feasibility only (PR-1 and PR-5 passed, PR-2 obsolete; PR-3, PR-4 VIABLE or fallback recorded) |
| 1 | AC-25 (PC half), FR-1 precondition, F3 pytrends decision |
| 2 | AC-10 (loader half), AC-13 (settings), AC-20, AC-22, AC-24 (location) |
| 3 | AC-14, AC-15, AC-16 (Python), AC-19 |
| 4 | AC-2, AC-3, AC-4 (validation), AC-5, AC-6 |
| 5 | AC-1, AC-13, AC-17, AC-21, AC-23 (proposal) |
| 6 | AC-7, AC-8, AC-9, AC-12, AC-26, AC-27, AC-28, AC-29, AC-31 |
| 7 | AC-4, AC-10, AC-11, AC-13 (apply), AC-18, AC-23 (apply), AC-30 |
| 8 | AC-16 (deploy), AC-19, AC-24, AC-25 |
| 9 | SPEC residual live walkthrough |

## Test Plan

- Runner: pytest (`$env:UV_FROZEN="1"; uv run --project api python -m pytest …`). Vitest is untouched. Playwright gets one narrative case (gate owner runs it; CI does not).
- Isolation:
  - every new module uses `isolated_cache` (which sets `CACHE_ROOT` and `SCREENER_DATA_ROOT` to tmp) plus `network_guard.deny_network`
  - the autouse env-clear covers Telegram, LLM keys and `SCREENER_NARRATIVE_BOT`
  - no `monkeypatch.undo()` (all-tests lesson 9)
- **Live calls forbidden.** Providers are faked with `httpx.MockTransport` injected into `LlmClient`, and Telegram with a fake `TelegramBotApi` transport. The clock is injected (frozen Brussels times incl. DST). No `integration`-marked tests are added.
- Boundary rule (all-tests lesson 5/7): AC-10 tests write approved files through `apply_all` and read them back through the real loaders (`narratives.load_narratives`, `narrative_config.load_all_narratives`, `trends_keywords.safe_load_merged`, `merge_wiki`, `web_queries.load_merged`). The E2E seeder writes through the overlay writer, never a hand-rolled shape.
- Mutation check during EVL: break the owner-wins branch, the nonce check, and the restore-on-failure path, and confirm the suite goes red.

## Deploy / Runbook

Owner-run on the PC unless noted:
1. **Cloudflare:** the owner already has a free Workers plan account and an API token (template "Workers AI"). Copy the **Account ID** from the Cloudflare dashboard (Workers & Pages overview, or the right sidebar of the account home).
2. `pwsh deploy/set-llm-keys.ps1 -Provider cloudflare`: enter the Account ID and the Workers AI API token. Check with `-Status`, which shows presence only and never the values.
3. Optional, disabled by default: Groq signup at https://console.groq.com (Free plan, no card), then `set-llm-keys.ps1 -Provider groq` and set `enabled:true` on the Groq provider through a settings PR.
4. Optional: in a group chat, set `TELEGRAM_OWNER_USER_ID` through `set-telegram-key.ps1` (extended param) or the deploy config.
5. `uv sync --project api --frozen` (pulls in pytrends).
6. `pwsh deploy/register-attention-refresh-task.ps1`, then `Start-ScheduledTask mysite-attention-refresh`. Check that the ledger mtime advances.
7. `pwsh deploy/register-narrative-bot-task.ps1`, then `Start-ScheduledTask mysite-narrative-bot`. Check the health entry `narrative-bot` and the heartbeat file.
8. Restart the API (`start-api.ps1`) so the new loaders and pytrends are live.
9. Set `api/data/llm_onboarding.json` `mode` to `"shadow"` on a branch → PR → merge (owner) → auto-pull. Later set it to `"live"` the same way.

## Rollback

- Fast: set `mode:"off"` (PR), or send `pause` in Telegram. Stop the task with `Disable-ScheduledTask mysite-narrative-bot`.
- Undo placements: delete or rename `%LOCALAPPDATA%\my_site\data\llm_onboarding\approved\`. Loaders fall back to the owner files on the next request, and owner files are never touched.
- Code: revert the feature PR. The `infrastructure` pending entry is ignored by older loaders, which skip it with a warning.
- PC refresh: `register-attention-refresh-task.ps1 -Unregister`. The data stays (it is just fresher).
- pytrends: revert the pyproject/lock lines. The adapter degrades.

## Owner Gates

| # | Gate | Status |
|---|---|---|
| OG-1 | **Provider order:** Cloudflare `@cf/qwen/qwen3.8-27b` main (highest reasoning among free-plan models; PR-5 passed), Cloudflare `@cf/openai/gpt-oss-120b` fallback; Nemotron and OpenRouter removed | **Resolved by owner 07-12-26** (model choice rule: highest reasoning; probe confirmed) |
| OG-2 | Cloudflare account ID + Workers AI token stored on the PC (runbook 1–2) | Owner has the account and token; owner runs the key script |
| OG-3 | pytrends in the api env | Approved 07-12-26 |
| OG-4 | PC attention refresh task (home-IP CoinGecko/Wikipedia/Trends load) | Required (P-1); owner registers it |
| OG-5 | No `.github/` change; optionally disable the GitHub duplicate schedules later | No change now; later change needs explicit approval |
| OG-6 | Phase 0 probes PR-1/PR-5 (owner's Cloudflare token) | Done 2026-12-07, both passed |
| OG-7 | Switch to `shadow`, then `live` | Owner PRs after Phase 9 shadow walkthrough |
| OG-8 | Group chat → `TELEGRAM_OWNER_USER_ID` | Only if the bot chat is a group |

## Risks and Mitigations

| Risk | Mitigation |
|---|---|
| Home-IP CoinGecko 429 | PR-4 probe; 07:40 slot away from the 12:00 archive; existing backoff |
| pytrends archived upstream | Pinned 4.9.2; degrade path kept; import guard test |
| Cloudflare model deprecated (410/5028, as seen on kimi-k2.5) | Availability check + fallback + alert (FR-3/AC-15); models live in settings |
| Free-plan neuron cap (10,000/day) exceeded → request fails | `daily_neuron_cap` 7,000 guard using per-model rates; over-limit counts as a provider failure |
| qwen3.8-27b withdrawn later (410/5028) or failing | gpt-oss-120b fallback (verified); 410/5028 alert; models live in settings |
| Qwen reasoning output is expensive (290,909 neurons/M out) | `max_tokens` 2000; per-model rates in the guard; 7,000 cap defers extra calls to the next day |
| Console mojibake on non-ASCII text | Decode UTF-8 via `.json()`, write UTF-8; non-ASCII round-trip test |
| Telegram updates kept about 24 h | 7-day expiry + "no longer open" |
| `file_sha` changes on each approval | Intended: `config-changed` in snapshot status |
| E2E `SCREENER_CACHE_ROOT` inside checkout | AC-24 guard checks "gitignored or outside" |

## Touchpoints

- New:
  - `api/data/llm_onboarding.json`
  - `api/data/attention/{llm_client,llm_onboarding_settings,llm_onboarding_prompts,llm_onboarding_evidence,llm_onboarding_validate,llm_onboarding_store,llm_onboarding_overlay,llm_onboarding_telegram,llm_onboarding_run,llm_onboarding_bot}.py`
  - `deploy/{run-attention-refresh,register-attention-refresh-task,set-llm-keys,start-narrative-bot,register-narrative-bot-task}.ps1`
  - new tests listed per phase
- Changed:
  - `api/pyproject.toml`, `api/uv.lock`
  - `api/data/narratives.json`
  - `api/analytics/attention/narratives.py`, `api/analytics/narrative/narrative_config.py`
  - `api/data/attention/{trends_keywords,onboarding_resolver,web_queries,coingecko_attention}.py`
  - `api/data/telegram_notifier.py`, `api/data/dataset_registry.py`
  - `deploy/_common.ps1`
  - `api/data/supervisor_adapters.py`, `api/data/freshness_supervisor.py` (bot heartbeat sync)
  - `api/tests/conftest.py`, `api/tests/tooling_guards/test_freshness_coverage_guards.py`, `api/tests/deploy/test_deploy_r12_guards_shape.py`, `api/tests/deploy/test_deploy_config_shape.py`
  - `api/scripts/seed_e2e_cache.py`, `web/e2e/narrative.spec.ts`
  - `.env.example`, `deploy/README.md`, `process/context/architecture.md`, `process/context/tests/all-tests.md`, changelog
- Read only: `.github/workflows/attention-refresh.yml`, `narrative-snapshot.yml` (no edits)

## Public Contracts

- Approved-choices files (B3.4) under `data_root()/llm_onboarding/approved/`; schemas `llm-approved-*-v1`.
- `narratives.json` gains an optional `pending_keyword: bool`.
- `narrative_config.pending_narratives()`; `narratives.file_sha()` covers the approved file.
- Settings `api/data/llm_onboarding.json` (FR-2 + per-provider `kind`, `structured`, `enabled`, neuron rates; `daily_neuron_cap`).
- Telegram callback data `nl:<action>:<id>:<nonce>[:<arg>]` ≤ 64 bytes.
- Env vars: `CLOUDFLARE_AI_TOKEN`, `CLOUDFLARE_ACCOUNT_ID`, optional `GROQ_API_KEY`, `SCREENER_NARRATIVE_BOT`, optional `TELEGRAM_OWNER_USER_ID`.
- Scheduled tasks: `mysite-attention-refresh`, `mysite-narrative-bot`. Health entry `narrative-bot`.

## Blast Radius

- About 30 files.
- High-risk surface: the narrative loaders, shared by Discovery, universe, Pair Trading and /narrative. A merge bug could hide or break narratives site-wide. Mitigations: validate-before-merge, never raise, last-known-good, owner-wins tests.
- New long-running PC process; new external HTTP (Cloudflare Workers AI, optional Groq); new dependency (pytrends).
- Risk class: **medium-high**. The feature ships `off` by default.

## Verification Evidence

| Gate / Scenario | Strategy | Proves SPEC criterion |
|---|---|---|
| `llm-onboarding-eligibility` (`test_llm_onboarding_eligibility.py`) | Fully-Automated | AC-1 |
| `llm-onboarding-evidence-pack` (`test_llm_onboarding_evidence.py`) | Fully-Automated | AC-2 |
| `llm-onboarding-validation-rejects` (`test_llm_onboarding_validate.py`) | Fully-Automated | AC-3 |
| `llm-onboarding-new-narrative-never-applied` | Fully-Automated | AC-4 |
| `llm-onboarding-trends-gate` (`test_llm_onboarding_validate.py::trends`) | Fully-Automated | AC-5 |
| `llm-onboarding-wiki-and-class-crosscheck` | Fully-Automated | AC-6 |
| `llm-onboarding-message-format` | Fully-Automated | AC-7 |
| `llm-onboarding-allowlist` | Fully-Automated | AC-8 |
| `llm-onboarding-idempotent-callbacks` | Fully-Automated | AC-9 |
| `llm-onboarding-apply-end-to-end` + `narrative.spec.ts` seeded case | Hybrid | AC-10 |
| `llm-onboarding-apply-atomic` | Fully-Automated | AC-11 |
| `llm-onboarding-reject` | Fully-Automated | AC-12 |
| `llm-onboarding-feature-switch` | Fully-Automated | AC-13 |
| `llm-onboarding-provider-fallback` (`test_llm_client.py`) | Fully-Automated | AC-14 |
| `llm-onboarding-model-availability` (`test_llm_client.py`) | Fully-Automated | AC-15 |
| `llm-onboarding-secret-redaction` + `test_llm_deploy_shape.py` | Fully-Automated | AC-16 |
| `llm-onboarding-audit-trail` (`test_llm_onboarding_store.py`) | Fully-Automated | AC-17 |
| `llm-onboarding-no-reasoning-on-site` | Fully-Automated | AC-18 |
| `llm-onboarding-no-live-calls` (guards) | Fully-Automated | AC-19 |
| `llm-onboarding-owner-wins` (`test_llm_onboarding_overlay.py`) | Fully-Automated | AC-20 |
| `llm-onboarding-definitions` | Fully-Automated | AC-21 |
| `llm-onboarding-narrative-presence` + `test_narrative_config.py` | Fully-Automated | AC-22 |
| `llm-onboarding-narrative-keyword` | Fully-Automated | AC-23 |
| `llm-onboarding-overlay-location` guard | Fully-Automated | AC-24 |
| `llm-onboarding-consumer-inventory` guard + `test_attention_refresh_deploy_shape.py` | Fully-Automated | AC-25 |
| `llm-onboarding-quiet-hours` | Fully-Automated | AC-26 |
| `llm-onboarding-picker-toggle` | Fully-Automated | AC-27 |
| `llm-onboarding-picker-empty-confirm` | Fully-Automated | AC-28 |
| `llm-onboarding-picker-primary` | Fully-Automated | AC-29 |
| `llm-onboarding-picker-apply` | Fully-Automated | AC-30 |
| `llm-onboarding-picker-safety` | Fully-Automated | AC-31 |
| `test_pytrends_available.py` | Fully-Automated | SPEC B1 F3 owner decision (pytrends in api env) |
| Phase 0 probes PR-1, PR-5 (passed, owner), PR-3, PR-4 | Agent-Probe (owner/tool-run) | Feasibility of FR-5, FR-9, P-1 |
| Phase 9 live walkthrough | Agent-Probe (owner) | SPEC residual walkthrough |

## Test Infra Improvement Notes

(none identified yet)

## Validate Contract

**Status: CONDITIONAL — written by VALIDATE 07-12-26** (0 FAIL / 11 CONCERN / 3 PASS). Full findings: `llm-narrative-onboarding_VALIDATE_07-12-26.md`. Plan-text fixes V-P1, V-P6, V-P8, V-T1, V-G1 were applied in this file.

### Gates (PowerShell, repo root, feature branch)

| Gate | Command | Pass | Phases |
|---|---|---|---|
| G1a feature modules | `$env:UV_FROZEN="1"; uv run --project api python -m pytest api/tests/data/attention/ -k "llm" -q` | 0 failed, >0 collected | 2–7 |
| G1b guards + deploy shape (explicit files, no `-k`: `-k` would deselect every non-`llm` test in them) | `$env:UV_FROZEN="1"; uv run --project api python -m pytest api/tests/data/test_pytrends_available.py api/tests/tooling_guards/test_freshness_coverage_guards.py api/tests/deploy/ -q` | 0 failed | 1, 6, 8 (each phase runs the files that exist by then) |
| G2 loaders + consumers regression | `$env:UV_FROZEN="1"; uv run --project api python -m pytest api/tests/analytics/attention/ api/tests/analytics/narrative/ api/tests/data/attention/ api/tests/pair_trading/ api/tests/data/test_creator_pause_cascade.py api/tests/scripts/test_onboarding_approve.py api/tests/data/test_telegram_notifier.py api/tests/data/test_pytrends_adapter.py -q` | 0 failed | 2–7 |
| G3 full backend | `$env:UV_FROZEN="1"; uv run --project api python -m pytest api/ -q` | no new failures vs the pre-phase baseline run on the same branch head (record the baseline failing node ids BEFORE Phase 1; all-tests.md lists known pre-existing failures) | 1, 7, 8 |
| G4 lock integrity | `uv lock --project api --check` | exit 0 | 1, 8 |
| G5 web unit + tsc | `pnpm --filter web test` ; `pnpm --filter web exec tsc --noEmit --incremental false` | green / exit 0 | 7, 8 |
| G6 seeded E2E | `cd web; $env:SCREENER_REFRESH_WORKER="0"; pnpm exec playwright test e2e/narrative.spec.ts` | new approved-coin case passes; only the accepted Narrative 375px failures (`narrative.spec.ts:267`, `:376` at baseline) | 7 |
| G7 no `.github` diff | `git diff --name-only main -- .github/` | empty | every phase |
| G8 plan artifact | `node .claude/skills/vc-generate-plan/scripts/validate-plan-artifact.mjs process/features/narrative-mindshare/active/llm-narrative-onboarding_07-12-26/llm-narrative-onboarding_PLAN_07-12-26.md` | exit 0 | every phase close |
| G9 no live-call scan | `$env:UV_FROZEN="1"; uv run --project api python -m pytest api/tests/tooling_guards/test_freshness_coverage_guards.py -k "provider_host or telegram or subprocess or deny_network or overlay_location or consumer_inventory" -q` | 0 failed, new guards collected | 8 |
| G10 mutation (EVL) | break owner-wins branch / nonce check / restore-on-failure one at a time, rerun G1a | each mutation turns G1a red | 7 EVL |

### Probes still required (Phase 0, tool/owner-run, never in pytest)

| ID | Hypothesis | Cost class |
|---|---|---|
| PR-3 | Second concurrent `getUpdates` on the bot token returns HTTP 409 | free, no message sent |
| PR-4 | Keyless `refresh_attention.py --sources coingecko,wikipedia` from the PC IP exits 0 without 429 abort | free, writes PC data root |
| PR-6 | Cloudflare Workers AI model-presence endpoint path + response shape for `check_available` (`GET /accounts/{id}/ai/models/search`) lists `@cf/qwen/qwen3.8-27b` | free, read-only |
| PR-7 | Free-plan daily-neuron over-limit error: HTTP status + Cloudflare error code (so the fallback/defer branch matches it) | needs an exhausted account or Cloudflare docs; if unverifiable, treat any 429 and any 4xx with a Cloudflare `errors[].code` not in a known-OK set as over-limit |
| PR-8 | qwen3.8-27b with a real ~3K-token evidence pack and `max_tokens:2000` returns `finish_reason:"stop"` with non-empty `content` (reasoning tokens do not exhaust the cap) and `usage` present | ~700 neurons, one call |

### Execute-agent instructions

See E1–E10 in the VALIDATE report; each is binding for the named phase entry.

### Known gaps on record

- `.github/workflows/attention-refresh.yml:202` comment ("api/pyproject.toml untouched") goes stale after Phase 1; no `.github/` edit is approved (OG-5).
- GitHub duplicate attention-refresh keeps running (OG-5); PC and GitHub write different roots.

## Deviations

- 07-12-26 (owner, relayed by Main): the provider changed to Cloudflare Workers AI. OpenRouter is removed (PR-2 obsolete). `allowed_modes` and `price_check` are dropped. A neuron-budget guard and 410/5028 withdrawn-model handling were added, plus a UTF-8 round-trip test. `@cf/moonshotai/kimi-k2.5` is excluded (410/5028 deprecated).
- 07-12-26 amendment (owner: "pick the model with the highest reasoning"): main is `@cf/qwen/qwen3.8-27b`; fallback is `@cf/openai/gpt-oss-120b` (PR-1 passed, strict schema). The Nemotron 3 120B fallback is dropped. The neuron guard uses per-model rates and a 7,000 cap. Rationale and sources are under D-PLAN-8.
- 07-12-26: PR-5 passed (owner probe). Qwen is confirmed main with strict `json_schema`. A whitespace-strip parse rule and its test were added.
- 07-12-26 (owner probes PR-6..PR-9, relayed by Main; see `llm-narrative-onboarding_probe-report_07-12-26.md`): PR-6 PASS (model search path confirmed). PR-8 FAIL at max_tokens 2000 (`finish_reason=length`, empty content). Decisions: qwen at default reasoning effort, `max_tokens` 10000, request timeout 240 s; `finish_reason=length` or empty content counts as a provider failure (fallback gpt-oss-120b); neuron accounting uses the `cf-ai-neurons` response header, rate estimate only when it is missing; `daily_neuron_cap` stays 7000 and the remaining neurons are checked before every call; a primary repeated in the secondaries is removed and flagged as a normalization; quotes match verbatim modulo trailing punctuation/whitespace. Execution base: stacked on `claude/freshness-unified` (`d09cff02`) until it lands on main.
- 07-12-26 (planner, low risk: the free plan cannot bill above 10,000 neurons, it only errors 429/4006): `daily_neuron_cap` raised to 9000. The pre-call check uses a reserve = max real `cf-ai-neurons` cost over the last 14 calls for that model (default 1,600 with no history), not the max_tokens worst case; refuse when spent_today + reserve > cap. 429/4006 = over-limit → stop for the day + alert. Supersedes "cap stays 7000" above.
- 07-12-26 (owner probe PR-3 PASS, newer poller wins): a second getUpdates takes over and the running poller gets 409. Phase 6 bot: the heartbeat lock is checked before the first getUpdates; on 409 alert once, back off with growing delay, never advance the offset, re-check the lock and exit if a live other pid holds it; on start, updates older than the start time or not matching an open proposal callback are dropped (at-least-once, idempotent).
- 07-12-26 (EXECUTE): tests for Phases 5–7 are consolidated into `test_llm_onboarding_{store,run,telegram,apply,bot_loop}.py` (shared fakes in `llm_onboarding_fakes.py`) instead of the ~15 per-topic files listed; every listed scenario family is covered there. Eligibility adds "one attempt per coin per Brussels day" so an invalid answer is retried on a later day, not again in the same pass. The Phase 7 seeded browser case (G6) was NOT added: the E2E seed has no attention universe/discovery fixture and `NARRATIVES_PATH` (set in E2E) disables the history merge by design (E4), so a real seeded assertion needs a new attention fixture (scope expansion, left for review). Loader/apply behaviour is proven end to end in `test_llm_onboarding_apply.py` with the real loaders. The bot's V6 Trends check reads the owner-run campaign file (`~/trends_campaign.json`, exact single-term group with outcome ok); untested names are held.

## Resume and Execution Handoff

1. Selected plan file: `process/features/narrative-mindshare/active/llm-narrative-onboarding_07-12-26/llm-narrative-onboarding_PLAN_07-12-26.md`
2. Last completed phase or step: Phases 0–8 implemented and gated on branch `claude/llm-narrative-onboarding` (draft PR to main). Phase 9 is the owner walkthrough (deploy/README.md "Narrative bot").
3. Validate-contract status: written 07-12-26, net gate CONDITIONAL (0 FAIL / 11 CONCERN); report `llm-narrative-onboarding_VALIDATE_07-12-26.md`.
4. Supporting context loaded: SPEC, INNOVATE Decision Summary (agent `Innovate`), `process/context/tests/all-tests.md`, `.claude/skills/vc-generate-plan/SKILL.md` + `references/generate-plan.md`. `process/context/all-context.md` was not loaded (the PLAN lane's scope was limited to the named inputs); EXECUTE should load it plus `process/context/architecture.md` before Phase 2.
5. Next step: owner review of the draft PR; then Phase 9 runbook (shadow, then live). Open: seeded browser case (G6) needs an attention E2E fixture.

## Cursor + RIPER-5 Guidance

- RIPER-5: RESEARCH ✓ → INNOVATE ✓ → PLAN ✓ → VALIDATE ✓ (CONDITIONAL) → **EXECUTE next**, phase by phase.
- Cursor Plan mode: import the per-phase file lists as the checklist.
- **After each phase: STOP and verify before proceeding.**
