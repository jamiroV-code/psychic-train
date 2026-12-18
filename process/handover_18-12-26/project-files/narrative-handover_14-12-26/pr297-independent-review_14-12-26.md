# PR #297 independent review (narrative P0 Foundation), 14-12-26

For the Gemini worker, at step 91. Reviewed head **cb2940ea**, base main 1c6bb9fd, worker commits 7be4343b..cb2940ea. Checked against PLAN r4, the REF envelope and the REPORT.

Three reviews were run: a mechanical scope check, a bot-side review (discovery pipeline) and a venue-side review (budget, ledger, close archive). Targeted tests were run in a Linux worktree: bot side 32 passed, venue side 161 passed (8 skipped, all Windows-only launcher tests).

**Verdict: not mergeable yet. There are 5 blockers and 10 should-fix findings.** Fix every finding, or record it in REPORT §8 with a reason (nits only), then push and tell the owner. Per the envelope, a finding that changes scope goes back to the owner, not into the code.

## Mechanical checks (passed)

- Every changed file is in the Touchpoints, or is a permitted docs or task-folder file. Two small pin edits fall outside the list but are needed:
  - `test_web_evidence.py:42` (field set)
  - `test_refresh_attention.py:148` (RUNNERS)
- No forbidden file is touched. `discovery.json`, `budget_shares.json` and the frozen records are unchanged.
- The only new skip is the opt-in benchmark (allowed). No test was deleted or renamed, and no assertion was removed.
- No other open PR overlaps these files.
- The worker's claimed fixes (median import, bullish/bearish) are in the head.

## Blockers

**R-1. CI fails on the head SHA.**
- `api — pytest` reports 2 failed, 8908 passed, 83 skipped (run 49375038370). The failing tests:
  - `test_v3_hash_pin.py::test_discovery_json_bytes_are_pinned`
  - `test_v3_parity_suite.py::test_discovery_json_bytes_are_pinned`
- Cause: the pin `26f70e18…` is the sha256 of a CRLF working copy (Windows autocrlf). The git blob, and the CI checkout, is LF: `bc90ac1f6ce6a83e28d04f559c97822ef348f3820320487fc1d1afd78ed3c209`.
- Fix: in both tests, hash `path.read_bytes().replace(b"\r\n", b"\n")` and pin the LF hash `bc90ac1f…`. Keep the test names. The test then passes on both the PC and CI.
- Also report the CI counts in REPORT §6. The local run (9000 passed, 35 skipped) is not the merge gate.

**R-2. Whole files were converted to CRLF.**
- 14 existing LF files were rewritten with CRLF on every line:
  - `discovery_history.py`, `signal_snapshots.py`, `sources.py`
  - `http_retry.py`, `registry.py`, `types.py`, `web_evidence.py`
  - `pair_trading/budget.py`, `models/discovery.py`
  - `test_http_retry.py`, `test_registry.py`, `test_web_evidence.py`, `test_pc_collector_guards.py`
  - the P0 PLAN
- The new `matcher_corpus.json` is CRLF too. `all-context.md` and `all-tests.md` gained CRLF lines.
- Effect: the diff shows 15,264/-3,528 instead of about 11,865/-129. Any other branch that touches `budget.py`, `sources.py` or `models/discovery.py` (Pair Trading in particular) will conflict on the whole file.
- Fix:
  1. Run `git config core.autocrlf input` in the worker clone.
  2. Convert every file listed by this command back to LF and commit:
     `git diff --name-only origin/main...HEAD | xargs grep -l $'\r'`
  3. Gate: `git diff --stat origin/main...HEAD` equals `git diff --ignore-cr-at-eol --stat origin/main...HEAD`, and that command lists no files.

**B-1. The alias loader is broken in production. It is missed because the tests use fakes.**
- `coin_aliases.py:35-38`: `q.coins[sym]` is a dict such as `{'name': 'Aave'}`. Iterating it adds the key `"name"` as an alias for every coin.
- Reviewer run:
  - `match(load_alias_table(), "what is your name?")` links 52 coins.
  - `"Cardano is up"` links nothing.
- `:40-43`: `getattr(km, "terms", {})` is always `{}`, because `KeywordMap` has `.entries`. So the Trends terms and labels (Pin 6) are never loaded.
- Fix:
  - Read `e.get("name")` from `q.coins`.
  - Read `term`/`label`/`topic` from `km.entries[sym]`.
  - Add a test on the real `load_alias_table()`: "Cardano" matches ADA, and "name" matches nothing.

**V-1. Tier 3 fetches shared tickers (pin 4, B1-8).**
- `refresh_attention.py:918` calls `archive_day(today, symbols, now)` without `universe_counts`.
- `close_fetch.py:145` only checks uniqueness `if universe_counts is not None`, so a ticker shared by two coins is fetched and stored under the wrong coin.
- The runner test mocks `archive_day(today, symbols=None, now=None)`, which locks the missing wiring in.
- Fix:
  - Build `universe_counts` from the universe rows in `_run_close_archive` and pass it.
  - Make `fetch_missing_closes` refuse when it is None.
  - Add a runner test that asserts the arguments.

**V-2. Tier 2 (pair bars) is dead in production.**
- `archive_day` uses `coin_ids` only for tier 2 (`close_archive.py:185`). The runner passes none, so tier 2 returns `{}` for every coin.
- Under P-10 outcome B2, 37 coins depend on tier 2.
- Fix: pass the symbol-to-id map from the universe rows. The same runner test covers it.

## Should-fix

**V-3. A tier 3 network error aborts the whole step.**
- `close_fetch.py:~155`: `httpx.HTTPError` (timeout or connect error) is not caught per coin. The remaining coins are skipped and no tier or missing summary is printed.
- Fix: catch it per coin, add a note and continue. Test with a MockTransport that raises.

**V-4. The host gate is missing.**
- Pin 4 says tier 3 is host-gated by `sources.gated_client`. `close_fetch.py:152` builds a bare `httpx.Client`.
- `test_close_fetch.py:211`, named `…through_the_host_gate_and_the_ledger`, stubs the pacer and proves only the ledger.
- Fix: use `sources.gated_client` (as `venue_lists` does) and test the gate.

**V-5. One `method` is used for all tiers.**
- `close_archive.py:~245` uses `method="close_archive"`. Plan step 72 gives a per-tier method (tier 1 `ohlcv-cache`), so the row records which tier produced it.
- Fix: commit per tier group with the tier's method.

**B-2. The breadth window is anchored to the scored day.**
- `discovery._breadth_for_day` is called with `end`. Pin 3 anchors it to the newest point at or before the scored day, as `_source_change` does.
- A source that is 1-3 days stale gets a false `low-breadth`.
- Fix: pass `min(end, last point date)`.

**B-3. One A1-8 case is unimplemented, and `_breadth_for_day` is untested.**
- A day whose value is not in the store still contributes sketches.
- `test_breadth_floor.py:~104` defines its own `breadth_fn`, so `discovery._breadth_for_day` is never exercised.
- Fix: implement the cross-check, and test the real function, including the missing-value case.

**B-4. The history chart gate becomes 90 when settings exist.**
- `discovery_history._score_day` (~:232-240) falls back to `DEFAULTS.history_gate = "fixed:90"` for versions with `source_settings`. Plan step 28 keeps the chart default at `cfg["min_history_days"]` (30).
- This does not show on v3, and it is not in §8.
- Fix: default to `min_history_days`, and add a test.

**B-5. Parity tests are weaker than their names.**
- `test_take_snapshot_without_profile_is_byte_equal_to_before_except_sources_newest` patches `build_discovery` and never compares with a pre-change record. Compare against a committed frozen record.
- The differential oracle never sets `source_impl` (the fallback chain) or `frozen` (the history-chart path). Add both to `_synth_world`.
- `test_shipped_config_has_no_source_settings_key` loops over `cfg["versions"]`, which does not exist. Loop over `weights_history`.
- `test_replay_count_is_147_files_and_9675_rows` will break on the next record commit. Pin with "at least 147", or pin the committed file list.

**B-6. `spacing.counted_points` is fragile.**
- It does not sort its input, so a negative gap re-anchors backwards.
- `round(gap/DAY)` uses banker's rounding, so exactly 12 h counts as a duplicate. The plan says "under 12 h".
- `registry.rolling_points` raises when `window_end_utc` is missing. Return a missing state per Failure Modes, or record the deviation.

**V-6. Tier 3 requests are heavier than planned.**
- The plan says limit 2 per coin per day. The code always uses `limit=SEED_DAYS` (120) once a coin has any gap, and re-parses the venue JSON per coin.
- Fix: use `limit=2` when only yesterday is missing, and cache the venue sets per run.

**V-8. Ledger details.**
- `LedgerPacer.report_remote` calls `budget.report(status=200)`. That clears `last_halt_status`, which resets 418 doubling. Do not overwrite the halt status.
- `budget.usage()` reports only `windows[0]`, but step 52 says per window and per caller.

## Nits (fix, or record in §8)

- **B-7:** `CRYPTO_CONTEXT` holds generic words ("spot", "trading", "coin", "swap", "wallet", "breakout") and applies message-wide. As a result, "near the trading floor" links NEAR. Consider a proximity window, or record it as known for P1.
- **B-8:**
  - Rotation mode ignores `smoothing_k`.
  - `sources._state` has a dead `not_applicable` branch.
  - `parse_gate` accepts "²" via `isdigit()`; use `isdecimal()`.
  - The new `shadow_dir` derives from `CACHE_ROOT` through `snapshot_dir`. That is the existing pattern; note it.
  - The `test_web_evidence.py` edit belongs in §8.
- **V-7:**
  - `scored_symbols` ignores `today`, and the runner passes the whole snapshot (watching coins, stables).
  - `tier_counts` counts candidates, not the rows written.
- **V-9:**
  - `test_no_second_database_connection_is_opened` only greps `"_connect"`. Add `sqlite3.connect` and `duckdb.connect`.
  - Decide whether `P0_TEST_FILES` should cover `test_http_retry.py` and the deploy shape test.

## Confirmed OK

**v3 parity at the code level.** With no `source_settings`, v3 results are unchanged:
- `_coin` keeps its six-tuple, and all new branches are off.
- `v3_oracle.py` is AST-identical to the base functions and independent of `discovery.py`.
- The oracle runs 500 worlds and the replay covers 147/9,675 rows with exact `==`.
- The payload key test runs through `TestClient` and patches `api.routers.discovery.build_discovery`.

**Budget on the existing 24 rows.** Behaviour is unchanged:
- `utc-day` and `halt` are opt-in.
- The day boundary is correct.
- A 429 on a halt row refuses until 00:00 UTC.
- The key-name check passes.

**Close archive.**
- Tag grammar is correct, and `hyperliquid` maps to `hyperliquid-perp:USDC`.
- `SYMBOL@PROVIDER` folders are never read.
- `commit_points(... "close_1d" ...)` is called as planned.
- Rows are flagged backfilled, and naming uses `collected_at`/`backfilled`/`method`.
- The coverage arithmetic is correct.

**Launcher.** The step sits after `pit` and is a one-line change.

**Hard rules.**
- `deny_network` is in every new test file.
- No `os.replace`/`.to_parquet` outside `cache.py`.
- No new database connection.
- No `first_seen`.
- No keys or salts are logged.

## After fixing

1. Re-run the parity trio, every touched test file, `test_p0_guards.py` and the SPEC pre-merge commands.
2. Run the full suite once (the envelope's budget is spent, so the owner approves this second run).
3. Push and wait for CI to go green on the new head.
4. Update REPORT §6, §8 and §9, then stop at `review` for a recheck.

---

# Recheck at 82248480 (14-12-26, 23:20 UTC)

**Verdict: all 5 blockers and all 10 should-fix items are fixed.**

**Line endings and CI**
- No CRLF is left in the code.
- `all-context.md` and `all-tests.md` are CRLF, as they are on main.
- `git diff --stat` equals `--ignore-cr-at-eol --stat` (12,219/-133).
- CI is green on 82248480: api 8921 passed, 83 skipped; web passed.
- No test was deleted or skipped. The only loosened assert is the replay count (`>= 147`), as asked in B-5.

**Fixes checked in the code**
- **R-1 (hash pin):** LF-normalised hash, `bc90ac1f…`, in both tests.
- **B-1 (alias loader):** reads `name` and `km.entries`. A real-table test now proves "Cardano" matches ADA and "name" matches nothing.
- **V-1/V-2 (close archive wiring):**
  - The runner builds `universe_counts` and `coin_ids` from the universe snapshot, and a runner test asserts them.
  - Tier 3 refuses when `universe_counts` is None.
- **V-3:** `httpx.HTTPError` is caught per coin, and there is a test.
- **V-4:** the host gate goes through `sources.gated_client`. `binance-spot` and `bybit-spot` are approved with collect scope, so tier 3 is live.
- **V-5:** each tier writes its own method (`ohlcv-cache`, `pair-bars`, `spot-fetch`). `tier_counts` now counts rows written.
- **V-6:** `limit=2` when only yesterday is missing, and venue sets are cached per run.
- **V-8:**
  - `report_remote` passes `status=None`, and `report()` leaves halt state alone in that case.
  - `usage()` adds a per-window, per-caller list.
- **B-2:** the breadth anchor is `min(end, as_of)`.
- **B-3:** only stored days count, and the real `_breadth_for_day` is tested.
- **B-4:** gate 90 applies only when `history_gate` is set explicitly.
- **B-5:** checks the key set against a committed record and loops over `weights_history`.
- **B-6:** input is sorted, "under 12 h" is a strict `<`, and `isdecimal`.

**Still open (nits, not merge-blocking)**
- **N-1 (new):** for a shared ticker, `_run_close_archive` passes the FIRST coin id in `coin_ids`. Tier 2 then stores that coin's pair-bar closes under the shared symbol.
  - Tier 3 already skips shared tickers. Tier 2 should do the same: leave a symbol out of `coin_ids` when `universe_counts[sym] > 1`.
  - Fix this, or record it in REPORT §8.
- **Earlier nits:** B-7, B-8, V-7 and V-9 should appear in REPORT §8, either as fixed or with a reason. Check this when the report update is pushed.

**Before merge (step 92)**
- The REPORT §6/§8/§9 push makes a new head. CI must be green on that exact SHA.
- `mergeable` must be true, with no overlapping open PR (none at 23:20 UTC).

---

# Recheck 2 at 2368a25a (14-12-26, 23:55 UTC)

The new commit changes only the REPORT (22+/3-). The report is LF, and the PR is not a draft, mergeable and free of overlapping open PRs.

**Verdict:** no open blocker or should-fix finding. The review side of step 91 is done.

Three things remain before the step 92 merge:
1. **Bring the branch up to date.**
   - main is 11 commits ahead: Pair Trading Slice 2, PR #298, merge e53133d7. None of those files overlap P0's.
   - Run `git fetch origin && git merge --no-edit origin/main` (no rebase, no force-push) and push.
   - Check that `git diff --stat origin/main...HEAD` still equals the `--ignore-cr-at-eol` version.
2. **CI green on that exact new head SHA.** On 2368a25a, `api — pytest` was still running at 23:55 UTC.
3. **N-1 (nit) is still neither fixed nor recorded.**
   - `refresh_attention._run_close_archive` keeps the first coin id for a shared ticker, so tier 2 can archive one coin's pair-bar closes under the shared symbol.
   - The 2-line fix: after building the maps, run `coin_ids = {s: c for s, c in coin_ids.items() if universe_counts.get(s, 0) == 1}`.
   - Alternatively, record it in REPORT §8.
