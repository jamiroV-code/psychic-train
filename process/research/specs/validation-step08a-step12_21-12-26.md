---
name: research:validation-step08a-step12_21-12-26
description: "Validation pass of Step 8A (research agent, r1.3) and Step 12 (/portfolio, r1.1) against main 5f330572 (21-12-26): both Gate PASS; sync notes to apply on the quant spec branch."
date: 21-12-26
---

# Validation: Step 8A r1.3 and Step 12 r1.1 (21-12-26)

> **History (note of 23-12-26).** Three facts below changed on 22-12-26: the Groq split on gpt-oss-120b is Step R 18, Step 8 18, Step 8A 12 (Step O r2.3 A6), the shared ledger is Step O's
> `llm_buckets.sqlite3`, and the pin on SQLite openers is 7 since PR #339.

Specs read from `claude/quant-step1-specs` (b7e41c95). Checked against `main` 5f330572 (129 commits newer than the
specs' last check). Method: every existing repo path the specs cite must exist on main (8A: 6 of 6, 14 others are new
files the spec creates; Step 12: 4 of 4, 8 new); every numeric fact on files that changed since was re-read; quota sums
re-done with Groq limits verified 19-12-26 (10 RPM, 100 RPD, 8K TPM, 200K TPD per model, free plan).

Applied on all 11 spec branches 21-12-26 (8A r1.3.1, Step 12 r1.1.1).

## Step 8A research agent r1.3

| # | Sev | Finding | Fix (apply on the spec branch) |
|---|---|---|---|
| V1 | MEDIUM | The Groq quota sum ("agent ≤ 20 + Step 8 CLI ≤ 20 + narrative cap ≤ the lowest per-model daily limit") predates Step R (D-48), which takes up to 30 calls/day on `openai/gpt-oss-120b` | Sum becomes agent ≤ 20 + Step 8 ≤ 20 + Step R ≤ 30 + narrative ≤ 30 ≤ 100 RPD on that model; `[PLAN VERIFY]` narrative's real cap on main |
| V2 | MEDIUM | 8K TPM is per model per account. 8A (≈ 5.5K per call), Step 8, Step R and the narrative bot pace only themselves, so two calls in the same minute from different services exceed 8K and get 429 | PLAN item for `llm_client.py`: a shared per-model minute token bucket in one state file under a file lock (all callers run on one host), plus 429 handling that honours `retry-after` and does not count as a failed attempt |
| V3 | LOW | Main #336 (21-12-26) added `cache.require_single_root()`; hand-run writer scripts must call it first, and `test_cache_split_roots.py` lists them. 8A's owner commands (`python -m api.research_agent run --once`, `resume`, `placebo`) write state | Those entry points call `cache.require_single_root()` first and join the test's list |
| V4 | LOW | Line cite drift: `cache.py:243` (chmod 0o644) is now `:278` | Update the cite |

Held on main: `PROVIDER_HOSTS` (llm_client.py:42), `DEFAULT_RESERVE` (:47), `class Budget` (:118); P0 pins
`len(SQLITE_CONNECT_ALLOWLIST) == 6`, `len(DUCKDB_CONNECT_ALLOWLIST) == 2` (test_p0_guards.py:146-147); 0644 temp
files in `_atomic_write_bytes`.

**Gate: PASS** (0 CRITICAL, 0 HIGH). V1-V4 are sync edits; none changes the design or D-46.

## Step 12 /portfolio r1.1

| # | Sev | Finding | Fix |
|---|---|---|---|
| V1 | LOW | Line cite drift: `cache.py:233` (`_atomic_write_bytes`) is now `:268` | Update F9 |
| V2 | LOW | Step 12 has no hand-run writer script today (collector unit + page upload). If PLAN adds one (e.g. a 1m candle catch-up CLI), it must call `cache.require_single_root()` (main #336) | Add a one-line `[PLAN VERIFY]` |

Held on main: the `PAGE_ROUTER_CONTRACTS` row for `portfolio.py` is already in (f); `ChartStatus.tsx`, `FreshnessStrip.tsx`, `epoch-sync.ts`, `keymap.ts`, `quant-mode.ts`,
`api/middleware/server_timing.py`, `PAGE_ROUTER_CONTRACTS`, LayerChart ^2.5 and Svelte 5 in `web/package.json`, P0
SQLite pin 6 (12A raises it in the same change). New on main since r1.1 (no conflict): dataset `pair_trading_feeds`,
`@axe-core/playwright` dev dependency. External facts (Hyperliquid info limits, ECB SDMX) were not re-probed; the
cloud container's network blocks them, and they were read on 18-12-26.

**Gate: PASS** (0 CRITICAL, 0 HIGH).
