# Zero-cost narrative pipeline P2: keyed sources (PLAN, lean)

**Status:** approved for EXECUTE by the owner ("you can make the briefing now", 16-12-26). This is a lean plan for one combined brief (owner rule: fewer, larger slices). No PVL loop, because the owner waived it for token cost; the planner checked the anchors at main. Gate: PASS (planner check).
**Inputs:**
- SPEC v2.3 P2 scope: S-06 GitHub, S-10 YouTube, S-11 TikTok through Monid, S-12 Farcaster; FR-13 ledger; FR-18 registration; FR-33 keys; Q6 A (no Reddit in v4); Q12 stream keys.
- RESEARCH sheets S-06, S-10, S-11, S-12.
- The P1a, P1b and P1c plans, whose patterns are reused as-is.

**Branch:** `claude/narrative-p2-keyed` from `origin/main`. One PR, built in four work packages.

## Overview

P2 adds four collectors, each **off** until the owner stores its key, approves its terms row and turns its switch on:

| Source id | Store | Provider | Value per coin per closed UTC day |
|---|---|---|---|
| `github_dev` (existing slot) | `github_dev` | GitHub GraphQL, read-only token | Distinct human commit authors over the 28 days ending D, on the coin's approved repos |
| `youtube_channels` | `youtube_channels` | YouTube Data API v3 key | Voice A_eff: channels on the curated list that uploaded a video mentioning the coin on day D |
| `farcaster` | `farcaster` | Neynar API key (free plan) | Voice A_eff over curated channels; voice = fid (salted hash) |
| `tiktok_rotated` | `tiktok_rotated` | Monid (free tier) | Creators (salted hash) posting about the coin in its rotation slot |

There is no scoring change: v4 weights are P3. There is no `discovery.json` edit, and v3 stays byte-identical.

## Decisions (final; the owner delegated design calls)

| Id | Decision | Why |
|---|---|---|
| D2-1 | **Where they run.** Steps are added to the P1b night launcher `deploy/run-attention-voices.ps1`, after the Telegram and news steps, one step per source, each with its own gate branch and time budget. This deviates from SPEC Q12 A (supervisor night datasets loaded by the API launcher). | The night launcher already exists and is proven. The keys then stay in one short-lived process, not in the always-on API, so there is less attack surface and no supervisor handler work. |
| D2-2 | **Keys.** New `deploy/set-stream-keys.ps1`, copied from the `deploy/set-attention-keys.ps1` pattern: DPAPI file `%LOCALAPPDATA%\my_site\stream_keys.dat`, `-Source github\|youtube\|neynar\|monid`, `-Status`, `-Remove`, hidden input, never printed. Only `run-attention-voices.ps1` reads it, through an `Import-StreamKeys` helper in `_common.ps1` that sets only the env vars of the step being run, then clears them. Env names: `NARRATIVE_GITHUB_TOKEN`, `NARRATIVE_YOUTUBE_KEY`, `NARRATIVE_NEYNAR_KEY`, `NARRATIVE_MONID_KEY`. Python reads them only inside the collector, and logs or stores none. | FR-33, Q12. The deploy guards are extended on purpose. |
| D2-3 | **GitHub repos** come from the approved `repos` in slice B's `coin_metadata.json` overlay (`llm_onboarding_overlay`), not from Electric Capital. | Already owner-approved in Telegram (INNOVATE-P1 fact 4; mandate). |
| D2-4 | **GitHub query.** Aliased GraphQL, 15 repos per query, `defaultBranchRef.target.history(since: D-27 00:00Z, until: D+1 00:00Z)` with `author { user { login } email }`, paging at most 3 pages per repo, and `rateLimit { cost remaining resetAt }` read on every query. Human = has a login, the login does not end in `[bot]`, and it is not in `BOT_LOGINS`. Forks and archived repos are skipped. The first run backfills up to 27 earlier days as `backfilled=True`. | S-06, BC-13. |
| D2-5 | **YouTube.** `channels.list?part=contentDetails` once per new channel to get its uploads playlist, cached in the overlay record. Then `playlistItems.list` per channel (maxResults 50, paging until the item date is before D 00:00Z, at most 2 pages) and `videos.list` (50 ids per call) for title and description, which are matched and then discarded. Never `search.list`. Each run asserts its quota use is at most 2,000 units. | S-10, BC-08. |
| D2-6 | **Farcaster** goes through Neynar `/v2/farcaster/feed/channels?channel_ids=...` (cursor paging until before D 00:00Z, at most 3 pages per channel). A 402 or 403 on the free plan means `skipped plan`, so the source stays off. There is no hub fallback in P2. | S-12, BC-09; P-07 decides. |
| D2-7 | **TikTok through Monid.** Rotation over the eligible universe: `ceil(N/100)`-day cycle, at most 100 calls a day, at most 45 in any 60 minutes, and at most 200 per UTC day across Monid (ledger row `monid`). A coin is measured only on its slot day and is missing on other days, never 0. The value is distinct hashed creators in the last 24 h before the run, stored with `window_end_utc` in `extra` (rolling, spacing rule). | S-11, FR-13. |
| D2-8 | **Lists.** YouTube (at most 80) and Farcaster (at most 20) channel lists are new overlays, approved in Telegram exactly like P1b's `channel-list` cards. This reuses `voice_lists` with new list names, the closed `kind` set, and `project`/`exchange` refused (`xk`). Seeds start EMPTY in this PR, and the planner drafts them in a follow-up brief. The sources therefore cannot switch on until a list is approved (bars: YouTube 20, Farcaster 10). | It keeps this PR buildable without list research. |
| D2-9 | **Shared rules** are the same as P1a/P1b: zero rule at 90% coverage plus canary for the list sources; shared-ticker refusal (`universe_counts` None means refuse); salted voice hashes (the P1b salt); text never stored; store names literal or constant; `positive=True`; `evidence_required` StoreSpecs; disabled DatasetSpecs; pending `sources.json` rows (`github-graphql`, `youtube-data-api`, `neynar`, `monid`); `budget_shares.json` rows; `system_toggles` switches `attention_github_dev`, `attention_youtube_channels`, `attention_farcaster`, `attention_tiktok_rotated`; one sources-panel helper row each. A 401 means `skipped key`, and a 418, 429 or 403 rate limit halts until 00:00 UTC. | Consistency; FR-10, FR-13, FR-18. |

## Implementation Checklist

Conventions:
- Tests first, seen red before the edit.
- PYT is `uv run --project api --frozen python -m pytest --tb=short --no-header -rfE`, and you read only `2>&1 | tail -n 60`.
- After each step, run only the files it touched, plus `$PARITY` (the v3 trio) at the end of each WP.
- Full suite once, at step 16.
- Every new test file carries `deny_network(`; parametrize ids are fixed strings.
- Runner tests go through the real `refresh_attention.main` or the real voices runner entry. Gate tests use a real temp `sources.json` (the P1b `approve_rows` helper). Never patch the function under test or spy on `gated_client`.
- Name every pin move in its step and keep `==`.

**WP0: Base and shared**
1. Run `git config core.autocrlf input`. Grep-verify these anchors and stop if any is missing:
   - `deploy/set-attention-keys.ps1`, `deploy/_common.ps1`, `deploy/run-attention-voices.ps1`
   - `voice_lists`, `tg_fetch.USER_AGENT` style, `voice_commit`
   - `llm_onboarding_overlay` repos field, `source_catalog` `github_dev`, `registry.py:43` (`StoreSpec("github_dev", kind="registry")`)

   If changing the existing `github_dev` StoreSpec breaks a v3 reader, keep its kind and add evidence through a new store `github_dev_ev`, and record it in REPORT §8.
2. Rows and registration for all four sources at once: `sources.json` (4 pending rows), `budget_shares.json` (4 rows: `api.github.com` GraphQL points per hour as documented, `youtube` 10,000 units per UTC day, `neynar` per its free plan, `monid` 45 per 60 min and 200 per UTC day), StoreSpecs, DatasetSpecs, catalog entries (`fetch_side="pc_side"`), switches, and panel helper rows. Tests: `test_p2_registration.py`. Pin moves: the committed-rows tests with a `P2_SHARES` literal, the dataset id-set pins, and the panel row list.
3. Keys: `deploy/set-stream-keys.ps1` plus `Import-StreamKeys`. Tests: `api/tests/deploy/test_stream_keys_shape.py`. It covers the file path, the four sources, no value printed, and that only `run-attention-voices.ps1` calls `Import-StreamKeys`. The guard words from P1b apply: no merge, stash, rebase, authorization, bearer, credential or password, and no literal `https://`, even in comments. Name the variables `$tok` and `$secret`.

**WP1: GitHub dev**

4. Pure `gh_parse.py`: build the GraphQL query and parse it to the authors per day; the human filter. Add it to `PURE_MODULES`.
5. Impure `github_dev.py`: token from env, the gate, the ledger reading `rateLimit`, repos from the approved overlay, closed days, 28-day distinct authors, first-run backfill flagged, and not applicable when a coin has no approved repo. Tests in `test_github_dev.py` cover: no token means `skipped key` with zero requests; 401; secondary rate limit halts; a bot login is excluded; a fork is skipped; partial pages for a coin mean that coin is not written that day.

**WP2: YouTube and Farcaster (list sources)**

6. `voice_lists` gains the lists `youtube_channels` and `farcaster_channels` (overlay validators, bounds 80 and 20, empty seeds, batch cards reusing the `channel-list` flow). Pin moves: `KINDS`/overlay names, as P1b did.
7. Pure `yt_parse.py` and `fc_parse.py`; add both to `PURE_MODULES`.
8. Impure `youtube_channels.py` and `farcaster.py` with the 90% rule, canary, quota assert, and 402/403 plan skip. Tests through the run functions, then through the real voices runner (step 12).

**WP3: TikTok through Monid**

9. Pure `monid_parse.py` (response shape check; a 200 with the wrong shape is a failure) and the rotation schedule (deterministic by coin id and day).
10. Impure `tiktok_rotated.py`: ledger `monid` with both windows, missing on non-slot days, `window_end_utc`, and creators hashed.

**WP4: Runners, launcher, close-out**

11. `refresh_attention` gets the runners `github_dev`, `youtube_channels`, `farcaster` and `tiktok_rotated` (`RUNNERS`, `ONBOARDING_STEPS`, `NO_COINGECKO_STEPS`; pin move `test_refresh_attention.py` set). Each is gated by `social_gate.source_enabled`.
12. `deploy/run-attention-voices.ps1` gets four steps after news, each gate branch before the step, keys imported only for that step, and time budgets of GitHub 300 s, YouTube 300 s, Farcaster 180 s and TikTok 600 s. Late-start cut-off as P1b. Tests: extend `test_attention_voices_deploy_shape.py`.
13. Through-`main` tests: `test_refresh_attention_p2.py` (each runner gets real args; with the switch off or the key missing, zero requests).
14. Guards: `tooling_guards/test_p2_guards.py` (honest UA, no key in any log or store, no `first_seen`, no `CACHE_ROOT`, no `os.replace(`/`.to_parquet(` outside cache.py, no `search.list`, no `api.telegram.org`).
15. Docs: `all-tests.md`, `context-changelog.md`, deploy README section "Stream keys".
16. Full suite once with `--deselect api/tests/data/attention/test_fixture_seams.py::test_fake_x_cookie_recorder_reports_duplicate_ct0`, then REPORT. Open the PR non-draft and stop at `review`.

## Owner steps after merge (OH-P2)

1. Create free keys: a GitHub fine-grained token (public repos, read-only), a YouTube Data API key, a Neynar free key, and a Monid key. Store each with `deploy\set-stream-keys.ps1 -Source <name>`.
2. Read each provider's terms and approve the four `sources.json` rows in one reviewed commit.
3. Switch on GitHub and TikTok first. YouTube and Farcaster wait for their list cards (planner follow-up brief).

## Touchpoints and forbidden

**New files:**
- `api/data/attention/gh_parse.py`, `github_dev.py`, `yt_parse.py`, `youtube_channels.py`, `fc_parse.py`, `farcaster.py`, `monid_parse.py`, `tiktok_rotated.py`
- `deploy/set-stream-keys.ps1`
- The tests named above

**Edited files:**
- `sources.json`, `budget_shares.json` (new rows only)
- Store, dataset and catalog registries; `social_gate`; the panel; `voice_lists`; overlay validators; `llm_onboarding_store` `KINDS`
- `refresh_attention.py`
- `deploy/_common.ps1` (`Import-StreamKeys` only), `deploy/run-attention-voices.ps1`, deploy README
- The named pin tests, `PURE_MODULES`, docs

**Forbidden:**
- `discovery.json`, v3 records, `web/**`, `.github/**`
- Existing rows
- The perp domain
- `deploy/run-attention-refresh.ps1`, and any API launcher key loading

## Validate Contract

Gate: PASS (planner check; PVL waived by the owner, 16-12-26).

- Step gates as listed; full suite once at step 16.
- CI must pass on the head: "api — pytest (1/2)", "(2/2)" and web.

**What this does not prove:** real provider payloads, quotas and free-plan scope. P-07 for Neynar and the owner's first nights decide those.
