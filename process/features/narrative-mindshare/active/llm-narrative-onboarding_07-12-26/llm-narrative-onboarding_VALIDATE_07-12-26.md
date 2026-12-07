# LLM narrative onboarding: VALIDATE report (07-12-26)

**TL;DR:** Net gate is **CONDITIONAL**: 0 FAILs, 11 CONCERNs, 3 PASSes. No design problem was found. Five problems were fixed directly in the PLAN text. Ten execute-agent instructions (E1–E10) and three new probes (PR-6, PR-7, PR-8) cover the rest. The highest risks are these:
- existing tests would read the owner's real approved files (fixed in the plan as V-T1)
- the R12 deploy guard would fail on the new DPAPI key script (fixed as V-P8)
- the `/system` health entry for the bot needs a heartbeat sync adapter (fixed as V-P6)

- Mode: DEEP. The plan touches the worker lifecycle, Windows scheduled tasks and secrets, across more than 5 packages.
- Execution: sequential. Agent spawning was disabled in this session. All checks were read-only against the working tree on `claude/freshness-unified`.
- Context loaded:
  - `process/context/all-context.md` (routing)
  - `process/context/tests/all-tests.md`
  - the deploy tests, tooling guards and loaders named below
  - the SPEC was not re-read in full (the PLAN carries the ACs)
- No live provider or Telegram calls were made.

## V1–V3 summary

- **V1:** The plan was readable. About 30 files are affected, in `api/data`, `api/analytics`, `api/tests`, `deploy`, `web/e2e` and `process/context`.
- **V2:** 4 Layer 1 dimensions and 10 Layer 2 phase checks were run, each answering the four questions.
- **V3:** 0 FAIL, 11 CONCERN, 3 PASS.

## I. Validation findings

### Layer 1: Infra / setup fit (CONCERN)

| Finding | Severity | Proposed fix |
|---|---|---|
| `register-archive-task.ps1` is at `deploy/pair-trading/register-archive-task.ps1`. Its lines 61-65 have no `IgnoreNew`. | CONCERN | **Applied:** the path is corrected to `:61-69`, and `IgnoreNew` is taken from `register-route-feeder-task.ps1:91-98`. |
| The PC launcher listed workflow lines 62/68/213/234 only. The workflow also runs `exchange_volume` (line 193) and `hyperliquid_volume` (line 200), which are GitHub-only today. Given F2, the PC never gets them. | CONCERN | **Applied (V-P1):** lines 193 and 200 are added, as non-fatal steps. `xsearch` is excluded explicitly. |
| The launcher commands lacked `--frozen`. Every other PC task uses `--frozen` (`register-route-feeder-task.ps1:87`). Without it, uv may re-lock the auto-pulled checkout. | CONCERN | **Applied:** `--frozen` is added. The parity test now compares `--sources` sets, not literal strings. |
| `pytrends` is absent from `api/.venv` (only `httpx` is in site-packages), confirming F3. `pytrends_adapter.py` is at `api/data/pytrends_adapter.py`, not under `attention/`. | ✅ PASS | — |
| `cache.data_root()` returns `CACHE_ROOT.parent` when `SCREENER_CACHE_ROOT` is set (`cache.py:80-81`), so `start-api.ps1` (data root + `\cache`) gives root = DataRoot. The bot and refresh launchers must export the same pair. | ✅ PASS | E3 |
| The working tree has uncommitted user changes, among them `api/data/freshness_supervisor.py`, which Phase 6 edits. | CONCERN | E1 |
| Workflow line anchors 62/68/213/234 match. The cron is 07:23 UTC, and the PC slot of 07:40 Brussels does not collide with the 12:00 archive. `NEVER_SCHEDULED` does not list `refresh_attention`. | ✅ PASS | — |

### Layer 1: Test coverage (CONCERN)

| Finding | Severity | Proposed fix |
|---|---|---|
| The proposed G1 applied `-k "llm"` to all listed paths. pytest `-k` would deselect `test_pytrends_available.py`, `test_attention_refresh_deploy_shape.py` and every non-`llm` guard test. | CONCERN | **Applied (V-G1):** split into G1a (`-k llm` on `data/attention/` only) and G1b (explicit files, no `-k`). |
| `isolated_cache` is opt-in (`conftest.py:13-16`). Most existing tests call `narratives.load_narratives()` / `narrative_config.load_all_narratives()` without it. After the merge they would read the owner's real `%LOCALAPPDATA%\my_site\data\llm_onboarding\approved\`, which makes them nondeterministic. | CONCERN | **Applied (V-T1):** an autouse conftest fixture points the overlay root at an empty tmp dir. It lands in Phase 2. |
| E2E: `fixture-config.ts:17` makes `E2E_CACHE_ROOT` a `mkdtemp` in `os.tmpdir()`, so `data_root()` = `%TEMP%` itself. Seeded `llm_onboarding/approved/` files would persist in the shared `%TEMP%` across runs. | CONCERN | E8 |
| `deny_network` is a plain function taking `monkeypatch` (`network_guard.py:11`), not a fixture. A guard checking "applies deny_network" must look for the `deny_network(` call. | ✅ PASS (note) | E9 |
| G3's baseline "06-12-26" is not a recorded count in `all-tests.md`. The latest full-suite row lists pre-existing failures. | CONCERN | **Applied:** G3 now compares against a baseline run on the branch head, recorded before Phase 1. |

### Layer 1: Breaking changes (CONCERN)

| Finding | Severity | Proposed fix |
|---|---|---|
| `narratives.load_narratives()` consumers that see the merged view: `discovery.py:492`, `discovery_history.py:295`, `sources.py:630`, `pair_trading/universe.py:61`, `check_trends_keywords.py:344`, `onboarding_approve.py:22`. `file_sha` is consumed by `signal_snapshots.py:117`. The plan lists Discovery, universe, Pair Trading and /narrative, but not `discovery_history`, `check_trends_keywords` or `onboarding_approve` ("already placed" now includes approved coins). | CONCERN | E4 |
| `load_narratives(path)` with an explicit path is used by tests and fixtures. Merging approved data into explicit-path loads would change their meaning. | CONCERN | E4 |
| The rollback claim "older loaders skip pending entry with a warning" holds: `_validate_entry` refuses empty `keywords` with a warning (`narrative_config.py:83-87`). | ✅ PASS | — |
| The correspondence ids exist: `ai-data-compute`, `real-world-assets`, `layer-2`, `memecoins` and `infrastructure` are in `attention_narratives.json`; `ai`, `rwa`, `l2s` and `memecoins` are in `narratives.json`. `infrastructure` is added in Phase 2. LINK is already in history `rwa`, which is allowed. | ✅ PASS | — |

### Layer 1: Security surface (CONCERN)

| Finding | Severity | Proposed fix |
|---|---|---|
| The R12 guard (`test_deploy_r12_guards_shape.py:237-345`) forbids `securestring` outside `set-lse-key.ps1`, `set-telegram-key.ps1` and the two `_common.ps1` import functions. It also forbids the words `authorization`, `bearer`, `credential` and `password`, and URLs with a literal host. `set-llm-keys.ps1` and `Import-LlmKeys` would break G3. | CONCERN | **Applied (V-P8):** Phase 8 extends the allowlist and the function-body strip, and states the word and URL rules. |
| The Telegram isolation test (`test_deploy_config_shape.py:502-528`) only names forbidden scripts. Nothing asserts that the LLM keys stay out of `mysite-api`. | CONCERN | **Applied:** Phase 8 asserts `Import-LlmKeys` appears only in `start-narrative-bot.ps1`. |
| Redaction: `SECRET_ENV_VARS` (`telegram_notifier.py:37-44`) adds the token and account id. The account id is in the Cloudflare URL path, so httpx error strings get it redacted via env. | ✅ PASS | — |
| STRIDE: spoofing is covered by the chat+user allowlist and nonce. Tampering is covered by the enum ids and verbatim quotes. Repudiation is covered by the audit log. Information disclosure is covered by DPAPI and redaction. DoS is covered by the neuron cap and budget. Elevation is limited: the bot writes only to the data root, with no git and no subprocess. | ✅ PASS | — |

### Layer 2: Per-phase feasibility

**Phase 0: Probes (CONCERN).**
- Mechanical: PR-1 and PR-5 are done. PR-3 and PR-4 are runnable.
- Gaps: three untested runtime behaviours had no probe. These are the `check_available` endpoint, which the plan itself marks `[INFERENCE]`; the over-limit error shape; and qwen's reasoning under `max_tokens:2000` on a ~3K-token pack (PR-5 used ~158 input tokens).
- Conflicts: none.
- Risk: PR-8. If reasoning eats the cap, the answer comes back with `finish_reason:length` and empty content.
- Mitigation: **Applied.** PR-6, PR-7 and PR-8 are added to the Phase 0 table.

**Phase 1: PC refresh (CONCERN).**
- Mechanical: all anchors were found, apart from the corrected archive path.
- Gaps: steps 193 and 200, and `--frozen`. Both are applied.
- Conflicts: the workflow comment at `attention-refresh.yml:202` ("pyproject untouched") goes stale. It is recorded as a known gap, because `.github/` edits are not approved.
- Risk: home-IP CoinGecko 429 (PR-4).

**Phase 2: Overlay and loaders (CONCERN).**
- Mechanical: these symbols were found: `merge_wiki:86`, `load_merged:912`, `placed_symbols:928`, `trends_keywords.load_merged:251`/`safe_load_merged:258`, `_validate_entry:69`, `load_all_narratives:142`, `file_sha:95`, and `min_coins` (in `memberships`). `pending_narratives` is new.
- Gaps:
  - test isolation (V-T1, applied)
  - the settings file path: the fitness guard (`test_freshness_coverage_guards.py:282`) forbids new `Path(__file__).resolve().parents[` outside the allowlist (E5)
- Conflicts: `narratives.validate` raises, so the merge must sit after owner validation and never raise.
- Risk: the site-wide loader merge. Mitigation: owner-wins tests, plus G2 run across all consumers.

**Phase 3: LLM client (CONCERN).**
- Mechanical: `httpx` is already a dependency (`pyproject.toml:16`), and `SECRET_ENV_VARS` exists.
- Gaps: the over-limit and model-search shapes are unverified. **VC-FEASIBILITY-PROBE-NEEDED** (PR-6, PR-7).
- Conflicts: none.
- Risk: the neuron estimate when `usage` is missing.

**Phase 4: Evidence / validation (PASS).**
- Mechanical: these were found:
  - `fetch_coin_detail:174`, which currently drops all but categories, name and platform; adding `description` is a contained change
  - `is_valid_term:47`/`is_valid_topic:43`
  - `QUALIFIERS:16`
  - `wiki_verdict:58`
  - `SUBREDDIT_RE:27`
  - `sanitize:35`
  - `CLASSES:17`
- Gaps: none.
- Conflicts: none.
- Risk: the description HTML strip. This is covered by the fixture test.

**Phase 5: Store and run (PASS).**
- Mechanical: `cache._atomic_write_json:252` and `onboarding_store.append_log:138` exist.
- The `os.replace` guard (only in `cache.py`) is satisfied by using the cache helper.
- Gaps: none.
- Conflicts: none.
- Risk: the state-transition table. It is covered by the store tests.

**Phase 6: Telegram and bot (CONCERN).**
- Mechanical: `TelegramBotApi` and `getUpdates` are new, and `pid_alive:136` exists.
- Gap: the health entry needs a supervisor heartbeat row. `system.py:197-201` reads `SupervisorStore` heartbeats, not files. **Applied (V-P6):** a `sync_narrative_bot_heartbeat` adapter, wired at `freshness_supervisor.py:1409`.
- Conflicts: `freshness_supervisor.py` is dirty in the working tree (E1).
- Risk: a new enabled `WorkerSpec` shows "not running" before the task is registered (E7).

**Phase 7: Apply / shadow (CONCERN).**
- Mechanical: `seed_e2e_cache.py` refuses unless `SCREENER_CACHE_ROOT` is set.
- Gap: the E2E data root is the shared `%TEMP%` (E8).
- Conflicts: none.
- Risk: restore-on-failure. It is covered by the atomic test and the mutation gate G10.

**Phase 8: Deploy and guards (CONCERN).**
- Gap: the R12 securestring and credential guard, plus the LLM-key isolation assertion. Both are **applied (V-P8)**.
- Conflicts: none.
- Risk: the key script's wording tripping `CREDENTIAL_WORDS`.

**Phase 9: Walkthrough (PASS).**
- An owner-run runbook. The paths are consistent with `data_root()`.

## Net gate

| Layer 1 dimensions | Status |
|---|---|
| Infra fit | CONCERN |
| Test coverage | CONCERN |
| Breaking changes | CONCERN |
| Security surface | CONCERN |

| Layer 2 sections | Status |
|---|---|
| Phase 0: Probes | CONCERN |
| Phase 1: PC refresh + pytrends | CONCERN |
| Phase 2: Settings, overlay, loaders | CONCERN |
| Phase 3: LLM client | CONCERN |
| Phase 4: Evidence / validation | PASS |
| Phase 5: Store + run | PASS |
| Phase 6: Telegram + bot | CONCERN |
| Phase 7: Apply / shadow | CONCERN |
| Phase 8: Deploy + guards | CONCERN |
| Phase 9: Walkthrough | PASS |

**Totals: 0 FAILs / 11 CONCERNs / 3 PASSes** (L1: 4 CONCERN; L2: 7 CONCERN, 3 PASS)

**→ Net Gate: CONDITIONAL.** There are 0 FAILs. Five plan-text fixes were applied (V-P1, V-P6, V-P8, V-T1, V-G1, plus the archive path, `--frozen` and the G3 baseline). The remaining concerns go to E1–E10 and the probes PR-6, PR-7 and PR-8. Proceed to EXECUTE Phase 0.

## IV. Proposed plan updates (all applied)

| # | What changes | Where in plan | Why |
|---|---|---|---|
| P1 | Add workflow lines 193/200 and `--frozen`, and exclude `xsearch` | D-PLAN-1, Phase 1 | F2: these sources never reach the PC; avoid re-locking the checkout |
| P2 | Correct the archive-task path and add the `IgnoreNew` source | Phase 1 | The file is in `deploy/pair-trading/` |
| P3 | Parity test compares source sets | Phase 1 | The launcher adds `--frozen` |
| P4 | Autouse overlay-root isolation in conftest, landing in Phase 2 | Phase 3 conftest bullet | Existing tests would read the real approved files |
| P5 | `sync_narrative_bot_heartbeat` plus supervisor wiring | Phase 6 | The health entry reads `SupervisorStore` |
| P6 | R12 guard allowlist and LLM-key isolation assertions | Phase 8 | G3 would go red |
| P7 | Touchpoints add `supervisor_adapters.py`, `freshness_supervisor.py` and the two deploy test files | Touchpoints | Completeness |
| P8 | PR-6/7/8 probe rows | Phase 0 | Untested runtime behaviour |
| P9 | Gates G1a/G1b split, G2 consumers widened, G3 baseline, G9, G10 | Validate Contract | `-k` deselection; consumer coverage |

## Execute-agent instructions

| # | Instruction | Trigger |
|---|---|---|
| E1 | The working tree on `claude/freshness-unified` has uncommitted user edits, among them `freshness_supervisor.py`. Branch from `main` (or ask Main which base to use). Never stash, reset or include those edits. If Phase 6 needs `freshness_supervisor.py`, edit it on the feature branch only. | Before Phase 1 |
| E2 | Record the G3 baseline (the list of failing node ids) on the feature branch head before any code. | Before Phase 1 |
| E3 | The `run-attention-refresh.ps1` and `start-narrative-bot.ps1` launchers must export `SCREENER_DATA_ROOT` and `SCREENER_CACHE_ROOT` with the same precedence as `start-api.ps1:25-44`. Otherwise `data_root()` differs from the API's. | Phases 1 and 8 |
| E4 | Merge the approved layer only on the default-path call (`path is None`, and for `narrative_config` only when no `NARRATIVES_PATH` override is set). List `discovery_history`, `check_trends_keywords` and `onboarding_approve` as merged-view consumers in the Phase 2 research report. | Phase 2 entry |
| E5 | Do not add a new `Path(__file__).resolve().parents[` in `llm_onboarding_settings.py`, because the fitness guard forbids it. Locate the settings file with `onboarding_settings.SETTINGS_PATH.parent / "llm_onboarding.json"`. | Phase 2 |
| E6 | Implement the over-limit and model-presence handling from the PR-6/PR-7 outcomes. If PR-7 stays unverified, use the plan's fallback rule and name it in the code comment and test. | Phase 3 |
| E7 | Register the bot `WorkerSpec` so that a missing heartbeat while `mode` is `off` or the task is unregistered does not page the owner every digest. Read how the digest treats `enabled=True` with no heartbeat, and report it before choosing. | Phase 6 entry |
| E8 | E2E: `data_root()` = `%TEMP%`, because `fixture-config.ts:17` uses `mkdtemp` in `os.tmpdir()`. Either nest the E2E cache root (`<mkdtemp>/cache`) or have the seeder clear `<data_root>/llm_onboarding/` before writing. Report the choice before editing the shared `fixture-config.ts`. | Phase 7 |
| E9 | The "every new test module applies deny_network" guard must look for a `deny_network(` call (it is a function, not a fixture). | Phase 8 |
| E10 | Use `cache._atomic_write_json` for all writes and restores, because a raw `os.replace(` outside `cache.py` fails the fitness guard. | Phases 5 and 7 |

## Feasibility probes needed

- VC-FEASIBILITY-PROBE-NEEDED: a second concurrent `getUpdates` on the bot token returns HTTP 409 — cost-class: free/no-send (PR-3)
- VC-FEASIBILITY-PROBE-NEEDED: keyless CoinGecko/Wikipedia refresh from the PC IP completes without a 429 abort — cost-class: free/writes PC data root (PR-4)
- VC-FEASIBILITY-PROBE-NEEDED: the Cloudflare Workers AI model-search endpoint path and shape list `@cf/qwen/qwen3.8-27b` — cost-class: free/read-only (PR-6)
- VC-FEASIBILITY-PROBE-NEEDED: the free-plan daily-neuron over-limit HTTP status and Cloudflare error code — cost-class: docs or exhausted account (PR-7)
- VC-FEASIBILITY-PROBE-NEEDED: qwen3.8-27b on a ~3K-token pack with `max_tokens:2000` returns `finish_reason:stop`, non-empty content and `usage` — cost-class: ~700 neurons, one call (PR-8)

## Backlog artifacts

None created. The known gaps are recorded in the PLAN Validate Contract: the stale workflow comment and the GitHub duplicate refresh (OG-5).
