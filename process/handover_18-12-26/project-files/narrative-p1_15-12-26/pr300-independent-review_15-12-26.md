# PR #300 independent review (narrative P1a, market sources), 15-12-26

For the Gemini worker, at step 53. Reviewed head **b555543a** on base main b16dc3d3 (the P0 merge), against PLAN-P1a r4 (with the owner answers), the REF envelope and the REPORT.

Three reviews were run:
- a mechanical check;
- a collectors, ledger and launcher review (93 targeted tests pass);
- a registration, bot card and bootstrap review (107 targeted tests pass).

The two blockers and R-2 were re-checked by hand in the code.

**Verdict: not mergeable yet. There are 2 blockers and 8 should-fix findings.**
- Fix every blocker and should-fix finding.
- Fix each nit, or record it in REPORT §8 with a reason.
- Push, then stop at `review` for a recheck.
- A finding that changes scope goes back to the owner.

## Mechanical checks

These passed:
- LF only: `git diff --stat` equals `--ignore-cr-at-eol` (7,319/-41). `all-context.md` and `all-tests.md` keep main's CRLF.
- The branch is up to date with main.
- No forbidden file was touched: `discovery.json`, `web/**`, the perp cache and `hyperliquid_volume` are all unchanged.
- The pin moves keep `==` (`P1A_SHARES`, `P1A_NEW_STORES`, `RUNNERS`, the sources row list, `SOURCE_SETS`).
- No test was deleted. The only new skips are the Windows-only launcher behaviour tests, as planned.
- Every new test file has `deny_network`. There is no new `os.replace`, `.to_parquet`, `CACHE_ROOT`, database connect or `first_seen`.

Notes:
- **M-1 (nit):** `process/context/context-changelog.md` was edited, but the envelope only owns `all-context.md` and `all-tests.md`. Keep the edit, and record it in §8.
- **M-2:** the step 52 local full suite was skipped. CI on the final head is the gate, and was still running at review time (`api — pytest` in progress, web green). Record the CI counts in §6 and the skip in §7.

## Blockers

**C-1. The unique-ticker rule does nothing in production.**
- Where: `refresh_attention.py:953-975` (`_run_perp_oi` and `_run_dex_activity`); `perp_oi.py:38-53` (`_unique_symbols`); `dex_activity.py` (the same fallback).
- Why: the runners call `perp_oi.run(symbols, client, today, sleep)` and `dex_activity.run(...)` without `universe_counts`. `symbols` comes from `_symbols()` (`:194`), which already removes duplicates with `dict.fromkeys`, so the `Counter` fallback can never see a count above 1.
- Effect: a ticker shared by two coins gets one venue contract's OI or pools stored under the shared symbol. This is the same bug class as P0's V-1.
- Why the tests missed it: the runner tests use a spy `run(symbols, client, today, sleep)` with no `universe_counts` parameter (`test_refresh_attention_p1a.py:55-56`, `:78`).
- Fix:
  1. Build `universe_counts` from `universe_store.read_latest()` in both runners, exactly as `_run_close_archive` does (`:915-940`), and pass it.
  2. Make `run` refuse when it is None.
  3. Add a runner test with a duplicate ticker in the snapshot: assert the argument is passed, and that no request or write happens for that ticker.

**R-1. The bootstrap's CoinGecko calls go out without the Demo key and without the `coingecko` source gate.**
- Where: `refresh_attention.py:876`; `dex_contracts.py:60-68` and `:99-107`.
- Why: `main()` always hands every runner a shared client (`:1036-1037`). So `collect_platforms(placed, client, ...)` gets a client, and `own_client` is False. The branch that builds `enrichment_probe._build_cg_client(...)` with the key header and `sources.gated_client("coingecko", "collect")` never runs in production. The key is only checked for presence (`:51`).
- Why the tests missed it: `test_dex_contracts.py:207` passes its own client, and the wiring test (`:322`) spies on `collect_platforms` without checking the client.
- Fix:
  1. Inside `collect_platforms`, always build the gated and keyed CoinGecko client. Ignore a caller's client, and take a `factory` argument only for tests.
  2. Or have `_run_enrichment` pass `client=None`.
  3. Add a test through `refresh_attention.main(["--sources", "enrichment"], ...)` showing the MockTransport sees the key header and the request passes the source gate.

## Should fix

**R-2. The price fallback reads a key that does not exist.**
- `dex_contracts.py:180` reads `coins[cid]["price_usd"]`, but `enrichment.json` writes `coingecko_usd` (`enrichment_probe.py:258`), as the plan says.
- Effect: a coin without a fresh `close_1d` is silently skipped. The test fixture invents `price_usd` (`test_dex_contracts.py:138`).
- Fix: read `coingecko_usd`, and make the fixture use the real shape (ideally built by the real `enrichment_probe` writer).

**R-3. Some card and dataset tests are weak or vacuous.**
- `test_dex_contracts_card.py:66` never calls `create` twice for the same batch. Test "one open record per batch", and a redraft after rejection.
- `test_dex_contracts_card.py:105` (`test_reject_writes_nothing`) calls `apply_decision` on a record that is already rejected. Drive the real approve and reject callbacks (`telegram._reject`, `_reasons_for("dex-contracts")`).
- `test_dex_contracts_card.py:93`: assert the applied entry shape: `coin_id`, `proposal_id` of 40 characters or fewer, at most 12 contracts, and `chain` equal to the CoinGecko platform id. Also check that existing `class`, `repos` and `defillama_slug` survive `Runner.apply_decision`.
- `test_p1a_dataset_specs.py:57`: pin the existing dataset rows literally as unchanged (plan step 39).
- `test_p1a_dataset_specs.py:35`: also assert that a toggle on with a pending terms row runs nothing (or point to the gate test that does).

**R-4. Proposal rejection reasons are not kept.**
- `dex_contracts.py:243-278` drops failing contracts with a bare `continue`, but the plan keeps the reason (no pool, below 50k, price mismatch) in the proposal.
- Fix: add the reasons, or record the deviation in §8.

**C-2. A partial DEX fetch is committed as a full day.**
- `dex_fetch.py:146-162` skips an address that returns 5xx or non-JSON. `dex_activity.py` (~`:166-185`) skips a chain that returns `None`.
- Effect: `aggregate` builds the day from an incomplete pool set. First write wins, so the undercount is permanent.
- Fix: if any address or chain fetch fails, write nothing for that coin that day (missing, not low). Test it with a multi-address coin and one 500.

**C-3. `pools_capped` over-flags.**
- `dex_activity.py` calls `is_capped(raw_pairs)` on the merge of every address on a chain.
- Fix: check the cap per response, inside `fetch_pools`.

**C-4. The `na` in the perp summary is wrong.**
- `perp_oi.py:369` computes `min(bn.na, hl.na)`, not the symbols missing on both venues. Ambiguous symbols are also counted as `na`.
- Fix: use the intersection of unresolved symbols, and give ambiguous symbols their own token.

**C-5. Gaps are never refilled after the first seed.**
- `perp_oi.py:114-115`: once a symbol has any OI point, the limit is 2 forever. A missed run (a halt, or the PC off for 2 days or more) leaves permanent gaps in OI, taker and long/short.
- Fix: size `limit` from the days since the last stored point, capped at 30. Rows older than yesterday stay `backfilled`.

## Nits (fix, or record in §8)

- **C-6:** a 200 response with weight above 1,920 raises before the paid payload is used (`perp_fetch.py:152-153`). Return the payload, then stop.
- **C-7:** Binance and Hyperliquid share one halt marker (`perp_oi`), so a 429 on either halts both for the day. Document it, or use per-venue markers.
- **C-8:** the probe scripts crash on a 200 with a non-JSON body. Stop cleanly instead.
- **C-9:** `_maybe_propose_contracts` still runs after `stopped=http-429|budget` (`dex_activity.py:211`). Skip it when the source stopped.
- **R-5:** for this kind, `_reasons_for` falls through to text reasons such as "wrong meaning". Add contract-specific reasons.
- **R-6:** shadow mode stores the whole merged `coin_metadata` as `would_apply` (`llm_onboarding_run.py:1143-1150`). Narrow it by batch.
- **R-7:** `api/analytics/attention/sources.py` imports `api.scripts.social_gate`, so analytics depends on a script. Move `source_enabled` to a neutral module.
- **R-7:** `merged_metadata_doc` overwrites an existing entry's `proposal_id`/`decided_at`. Note it, or keep the earlier link.
- **M-1:** see the mechanical checks above.

## Confirmed OK

**Rate-limit safety**
- 418 and 429 are never retried; `_RETRY_STATUSES` is `(500, 502, 503)`.
- The first 418 or 429 writes a utc-day halt, and `LedgerRefused` becomes a stop.
- The weight stop is at 1,920.
- Every request goes through `sources.gated_client` and `LedgerPacer`, including the Hyperliquid POST.
- Existing budget rows are untouched.
- Halt markers are written atomically under `cache_root()/_state/halt`.

**Data**
- Binance closed-day keying: yesterday is live, older days are backfilled.
- USD OI with base OI times scale in `extra`; the 18 scale entries match `ALIASES`.
- Hyperliquid OI is `openInterest x oraclePx`, with `window_end_utc`. HIP-3 and delisted markets are dropped.
- Funding is signed. OI, ratios, volume and DEX use `positive=True`.
- DEX keeps only base-token pools at or above 50k, deduplicated, with the case rule set per chain.
- Not-applicable coins are never written.

**`web_evidence`**: `signed` is threaded through both branches, and the new extra keys are validated.

**Runner and launcher**
- Gated by the toggle plus `permits("collect")`.
- Time budgets of 300 s and 180 s end in `partial`, and the pass continues.
- The `.ps1` gate branch comes before `$socialEnabled` (`:136-141`) and uses its own gate logs. These steps get no keys, and the dry run lists the gates.

**Registration and v3**
- v3 parity holds: no `discovery.json` diff, and catalog `pc_side` and stores do not reach v3 reads.
- `KNOWN_LAG_DAYS` is unchanged.
- The 8 StoreSpecs are `evidence_required`.
- The `dexscreener-pairs` row is pending, scope false, with a label. `permits("collect")` is false for all three rows on the real file.
- The DatasetSpecs are disabled, with domain `attention`.
- The panel rows are additive.
- The bootstrap excludes native coins, applies the liquidity and price checks (a forged 3x-price pool is rejected), and only writes through `apply_all`.

## After fixing

1. Re-run every touched test file, the parity trio, `test_p1a_guards.py` and the SPEC pre-merge commands.
2. Push, and wait for CI to pass on the new head.
3. Update REPORT §6, §7, §8 and §9, then stop at `review` for the recheck.

---

# Recheck 1 at a2afbf27 (15-12-26, about 02:35 UTC)

**Verdict: not mergeable yet.** One gap is left in each blocker fix (F-1, F-2), plus a few small cleanups. Everything else is fixed and verified.

**Checks run**
- The fix diff is LF-clean: no CR bytes, and the stat is the same with and without `--ignore-cr-at-eol`. The branch is up to date with main.
- Cloud worktree run of the touched P1a suites plus the parity trio: 131 passed.
- Cloud run of the guards plus `api/tests/data/attention` and `api/tests/scripts`: 4,535 passed, 1 failed, 36 skipped. The failure, `test_fixture_seams.py::test_fake_x_cookie_recorder_reports_duplicate_ct0`, also fails on main in this cloud box (network reset), so it is not from this PR.
- CI on a2afbf27: web passed. `api — pytest` was still running at recheck time; the b555543a run was cancelled when the new head was pushed.

**Verified fixed:** C-1 (with the F-2 gap below), R-1 Demo key part (with the F-1 gap below), R-2, R-3, R-4, R-5, C-2, C-3, C-4, C-5, C-8 and C-9. M-1, M-2, C-6, C-7, R-6 and R-7 are accepted as recorded in REPORT §8. The new `ambig=<n>` token is accepted. Nothing outside the tests parses the perp_oi status line.

## Must fix before merge

**F-1. The CoinGecko source gate never applies, and the new test can't detect it.**
- `enrichment_probe._build_cg_client` calls `sources.gated_client("coingecko", "collect", _mk)`. There is no `coingecko` row in `sources.json` on main or on this branch; the rows are `coingecko-coin-detail`, `coingecko-supply` and so on.
- So `gated_client` returns None, and `_build_cg_client` falls back to `_mk()`, an ungated client. Checked in the worktree: `permits("coingecko","collect")` is False, `permits("coingecko-coin-detail","collect")` is True, and `gated_client("coingecko", ...)` returns None.
- The R-1 test spies `gated_client` and passes the call through. It asserts that the gate was called, not that the gate allowed the call, so it passes while the gate refuses.
- Today this sends no unapproved traffic: the host is approved under `coingecko-coin-detail`, the Demo key is sent and the ledger counts each call. But revoking that row would not stop these calls.
- This came from slice B (760a1669), and my PLAN step 35 said to copy that path, so this is not the builder's fault.
- Fix, in `dex_contracts.py` only:
  - Get the keyed client through `sources.gated_client("coingecko-coin-detail", "collect", <factory that adds the Demo key header>)`, without the fallback.
  - When the gate returns None, return `fetched=0` with a skip flag and make zero requests. The enrichment line then shows `dexp=0`.
- Tests, with no spy on `gated_client`, using the temp sources-file helper:
  - With the `coingecko-coin-detail` row pending, `refresh_attention.main(["--sources","enrichment"], ...)` makes zero CoinGecko requests.
  - With the row approved, there is exactly one request, and it carries the Demo key header.
- Leave `enrichment_probe.py` alone in this PR. Its own use of the same helper is a slice B follow-up that I will brief separately.

**F-2. The runners never pass None, so a missing snapshot skips the shared-ticker rule.**
- `_universe_counts()` (`refresh_attention.py:953`) returns `{}` when `universe_store.read_latest()` is None or has no `coins`.
- `run()` only refuses when `universe_counts is None`, so that guard can never fire from the runners.
- With `{}`, `counts.get(sym, 1)` makes every symbol count as unique. In that state `_symbols()` falls back to the `wiki_articles.json` keys or `DEFAULT_SYMBOLS`, and those symbols are fetched with no shared-ticker check.
- Fix: `_universe_counts()` returns None when the snapshot is missing or `coins` is not a non-empty list.
- Test: through `refresh_attention.main`, with `read_latest` returning None, assert that both lines start with `skipped` and that no request is made.
- `_run_close_archive` has the same `{}` pattern from P0. Leave it for the same follow-up.

## Small cleanups (same push)

- N-1: `test_shared_ticker_in_universe_snapshot_is_never_fetched_or_written_through_runners` is defined twice, at `test_refresh_attention_p1a.py:154` and `:227`, so only the second copy runs (ruff F811). Delete one copy.
- N-2: unused imports at `test_dex_contracts.py:5` (`json`) and `:353` (`dex_contracts`).
- N-3: `test_a_disabled_dataset_never_runs_in_the_supervisor` now asserts that the committed terms rows are pending. The owner's terms commit after merge must update this assertion in the same commit. Add a note to the REPORT owner-handoff list.

## After fixing

1. **Testing rule (owner, 15-12-26):** after each fix, run only the test files that fix touched, plus the parity trio. Do not run the full suite locally again: CI runs it on every push.
2. Push, wait for CI to pass on the new head, update REPORT §8, and stop at `review` for recheck 2.

---

# Recheck 2 at 889a19af (15-12-26, about 02:45 UTC)

**Verdict: review passed.** All findings are fixed. The PR can merge once `api — pytest` passes on 889a19af.

- F-1 fixed:
  - `dex_contracts._gated_cg_client` uses `gated_client("coingecko-coin-detail", "collect", ...)` with no fallback.
  - When the gate refuses, the module returns early with zero requests.
  - The test uses a real temp `PAIR_TRADING_SOURCES_PATH` file with no spy: pending gives 0 requests, approved gives 1 request that carries the Demo key.
- F-2 fixed: `_universe_counts()` returns None when the snapshot is missing or has no coins, or when there are no counts. The new runner test asserts that both lines are `skipped` and that no request is made. The dispatch tests now pin the exact counts.
- N-1, N-2 and N-3 are fixed. The terms-commit note is in REPORT §10.
- LF is clean, the branch is up to date with main, and no other open PR touches its files (checked against #299 and #301).
- Cloud run of the guards, `api/tests/data/attention`, `api/tests/scripts` and the parity trio: 4,546 passed, 1 failed, 36 skipped. The one failure, `test_fixture_seams.py::test_fake_x_cookie_recorder_reports_duplicate_ct0`, also fails on main in the cloud (network reset).
- Nit, no push needed: there is an unused `timezone` import at `dex_contracts.py:10`. It gets cleaned up in P1b's first step.
- After merge, check CI on the merge SHA. If PR #301 merges first, the api job shows up as two checks, "(1/2)" and "(2/2)".
