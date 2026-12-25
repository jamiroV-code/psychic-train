---
name: spec:step-o-audit-amendments
description: "Step O amendments after the owner's audit of 22-12-26. Read after r2.1 and r2.3; where they differ, this file wins."
date: 22-12-26
---

# Step O: audit amendments (22-12-26, main 6e68b9db)

Read order: `step-O-site-operator-spec-r2.1.txt` (or the PDF), then `step-O-site-operator-spec-r2.3-amendments.md`, then this
file. The numbering continues r2.3.

## A17. PRs #343 and #344 are merged

Read "open" and "once PR 344 is merged" in A0, A2 and A15 as done. `maxCost: 0` is on main (`monid_client.py`). O-1 has no PR to
wait for; it still follows the build order.

## A18. Package name: `api/site_operator/`

Read `api/operator/` as `api/site_operator/` and `api/tests/operator/` as `api/tests/site_operator/` everywhere (1.2, 8.3,
AC-O-6, AC-O-15). A folder `operator` in `api/` hides Python's standard module `operator` when Python starts in `api/`:
checked, even `import collections` fails. The page `/system/operator`, the file `api/routers/operator.py` and the unit names
do not change.

The PR that creates the package, like Step 9 X1:
- adds `"site_operator"` to the wheel packages in `api/pyproject.toml` and to `test_api_wheel_packages_unchanged`;
- adds `"site_operator"` to both scan tuples in `test_freshness_coverage_guards.py` (`find_raw_atomic_write_violations`,
  `find_storage_and_db_violations`), with one planted violation each.

## A19. The shared ledger `llm_buckets.sqlite3` (O-1)

- One opener: new module `api/data/attention/llm_buckets.py`. `llm_client.py` calls it and never calls `sqlite3.connect`.
- `SQLITE_CONNECT_ALLOWLIST` gains that file, and the count in `test_p0_guards.py` goes up by 1 from the number on main.
- File: `<SCREENER_DATA_ROOT>/state/llm/llm_buckets.sqlite3`, WAL, `BEGIN IMMEDIATE` per reservation.
- It is the only Groq and Cloudflare bucket for Steps O, R, 8 and 8A. Budget keys: `step_o`, `step_r`, `step8`, `step8a`,
  `onboarding_bot`. Shares as in A6. No other step builds a bucket.
- This settles the open point in A2: Cloudflare neurons are counted here for the bot and the gateway together. The bot's
  `budget.json` keeps its own 20 calls a day and its 9,000 check, so the bot's tests do not change; the shared count is an
  extra check before each send. AC-O-29 tests the two together.
- **Plan of the Cloudflare account (owner, 25-12-26): Workers Free, no payment method saved.** Beyond the free 10,000
  neurons a day Workers AI answers HTTP 429, error code `3036` ("You have used up your daily free allocation of 10,000
  neurons", https://developers.cloudflare.com/workers-ai/platform/errors/, read 25-12-26), and never bills. A move to
  Workers Paid would bill any overage with no 0 USD cap for Workers AI, so it needs the owner's explicit decision first.
  `llm_onboarding_settings.py:57` lists `over_limit_codes = (4006,)`; `3036` joins it in O-1 (today the client also
  stops on any Cloudflare 429, so nothing is billed or retried meanwhile).
- O-1 also creates `LLM_CLIENT_IMPORTERS` in `test_freshness_coverage_guards.py`: the modules outside `api/tests/` that may import
  `llm_client`. Start: `llm_onboarding_bot.py`, `llm_onboarding_validate.py` and the gateway module of `api/site_operator/`. R4a adds
  `api/data/repair/proposer.py`; Step 8 adds `api/data/research/llm_discovery_client.py`. A planted import fails red.

## A20. One writer for the proposal store

`llm_onboarding_store.py` on main keeps one JSON file per proposal and says "Single writer: the narrative bot". It has no lock.
r2.1 1.1 and 1.3 let two units write it. That changes:

- The bot process stays the only writer of the store, the overlays and the Telegram messages, and the only reader of
  Telegram updates. From O-4 this process is the unit `mysite-operator-apply`, which takes the place of `mysite-narrative-bot`.
- The LLM task never writes the store. The writer puts one request file per job in `state/operator/requests/llm/`; the LLM task
  answers with one file in `state/operator/results/llm/`. Files are written once through `cache._atomic_write_json`, named by job
  id. The writer checks each result against its request and schema, stores it, then deletes both files.
- Step R requests do not pass through this store. `mysite-api` writes them to the same folder with priority P1 and reads its own
  results (ops section (k)). The LLM task takes P1 before P2 to P5. This replaces `step_r_episode` in the queue of r2.1 1.1. The
  bot passes the owner's Telegram answers about repairs on as files in `results/owner/`.
- A result with an unknown job id, a wrong hash or a broken schema goes to `rejected/` and counts as a failed call.
- "Columns" in 1.1 and 8.3 are optional fields in the JSON record, with defaults, so old records still load. The store stays
  JSON; the ledger in A19 is the one new database.
- A5 says the apply task holds no LLM key. The bot holds LLM keys today for its own calls. Through O-1 to O-3 it keeps
  them for those calls only; every new Step O call goes through the LLM task. At O-4 the bot's own calls move too, and
  the keys leave its environment.
- New criterion **AC-O-30**: with the LLM task writing 200 results while the writer runs, no record is lost or written twice;
  a guard test finds no call to a store write function outside the writer's modules.

## A21. Page and router

- `web/app/system/operator/page.tsx` mounts `<FreshnessStrip />` (`freshness-coverage-guard.test.ts` fails otherwise) and is
  added to `web/e2e/route-inventory.ts`. It is linked from `/system`, not from the rail, and has the chord `g u` (Step 4).
- `api/routers/operator.py` joins `UTILITY_ROUTERS`, like `system.py`: it lists audit facts and quotas, and serves no chart data.
  It stays GET-only.

## A22. Launchers and the key guard

`test_llm_keys_isolated_to_narrative_bot_only` lets only the bot's launcher load LLM keys. O-1 adds the launcher of the LLM task by
name and pins what it may load. Step R phase R4a runs inside that task and needs no entry of its own.
`step_o_spikes.py` needs nothing more: its exemption from the provider-host guard and the test that nobody imports it are on this
spec's branch and go to main in the same PR as the script. That branch has an older copy of `test_freshness_coverage_guards.py`:
the PR adds only the exemption, the import scan and its test to the file as it is on main, and does not replace the file (it
would drop three Pair Trading routers).

## A23. Units, users and keys on the laptop

The one table is in the ops spec, section (k). It replaces the unit table in r2.1 1.3 for names, users, env files, paths and
guard profiles. The variable is `CLOUDFLARE_AI_TOKEN` with `CLOUDFLARE_ACCOUNT_ID` (as on main), not `CLOUDFLARE_API_KEY`.

## A24. Page question (Step Q, approved 23-12-26)

The page question of `/system/operator`: "What did the operator change, and what waits for me?" Its main surface is the list of waiting items. Its PLAN also writes the budget file of the page (Step Q section (b); rule in handover section 7). No change of scope.
