# Validate Contract: narrative-zero-cost-pipeline-p1a

**Date:** 15-12-26
**Branch:** `claude/narrative-p1a-market`
**Base:** `f21b8004` (`claude/narrative-p1a-market` `8ad773f1` merged with `origin/main` `b16dc3d3`, P0 PR #297)

## Hard Rules (Every Commit & Gate)
- LF endings only (`git config core.autocrlf input`; `git diff --stat == git diff --ignore-cr-at-eol --stat`).
- `$PARITY` (`test_v3_hash_pin.py`, `test_v3_differential_oracle.py`, `test_v3_parity_replay.py`) green in every gate.
- `api/data/discovery.json`, committed frozen records under `api/data/cache/attention/signals/`, `hyperliquid_volume`, `web/**`, `.github/**`, `scripts/**` untouched.
- Every new test file carries autouse `deny_network(monkeypatch)` and uses `httpx.MockTransport` (zero live provider calls).
- No `os.replace(`, `.to_parquet(`, `cache.CACHE_ROOT` (in new modules), `sqlite3.connect(`, `duckdb.connect(`, `first_seen`, or `EVASION` vocabulary (in pure modules).
- No secrets, no live probes run by agent, never touch live checkout `C:\Users\jamir\Documents\my_site`.
- 418 and 429 are never retried (`retry_statuses=(500, 502, 503)` -> `SourceStopped`).
- Owner answers recorded (`8ad773f1`): OQ-P1a-1 yes (build `dex-contracts` batch card, steps 36–38), OQ-P1a-2a switches `attention_perp_oi` and `attention_dex_activity`, OQ-P1a-2b shared terms record, OQ-P1a-3 probe output is FR-18 record.

## Package Gates
- **WP0 (steps 1–5):** Anchors verified, LF config set, `p05_dexscreener_probe.py` & `p06_futures_probe.py` + `test_p1a_probe_scripts.py` + `$PARITY`, out-of-tree baseline & SPEC pre-merge commands recorded.
- **WP1 (steps 6–14):** `source_catalog.py`, `registry.py` (8 stores + `P1A_NEW_STORES`), `sources.json` (`dexscreener-pairs` pending), `web_evidence.py` (new extra keys + `signed=True`), `budget_shares.json` (`binance_futures_data`, `dexscreener` + `P1A_SHARES`), `source_halt.py`, `http_retry.py` (`method="POST"`, `json=None`). Draft PR opened after WP1.
- **WP2 (steps 15–21):** `perp_symbols.py` (pure, `PURE_MODULES`), `perp_fetch.py` (Binance OI, funding, taker/long-short ratios), `perp_oi.py` (Binance side).
- **WP3 (steps 22–25):** Hyperliquid `metaAndAssetCtxs` (`perp_oi_hyperliquid`, `funding_hyperliquid`, `hl_volume_ctx`) + `perp_oi` run coordinator with time budget.
- **WP4 (steps 26–33):** `dex_pools.py` (pure, `PURE_MODULES`), `dex_fetch.py`, `dex_activity.py`.
- **WP5 (steps 34–38):** `dex_contracts.py` + `_run_enrichment` sub-step + `dex-contracts` Telegram batch card (`llm_onboarding_{store,telegram,run}.py`).
- **WP6 (steps 39–45):** `dataset_registry.py` (2 disabled specs), `social_gate.py` (`--system`), `refresh_attention.py` (`_run_perp_oi`, `_run_dex_activity`), `deploy/run-attention-refresh.ps1` (per-source gates + steps), `sources.py` (2 additive panel rows).
- **WP7 (steps 46–56):** `test_p1a_guards.py`, context docs (`all-context.md`, `all-tests.md`), OA-P1a-01 read-only scan, 5 SPEC pre-merge commands, 1 full `PYT api -q` + baseline compare, PR ready, stop at Step 53 `review` for independent review before merge.
