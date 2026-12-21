# Validation: Step O (Site Operator) spec r2.1 (21-12-26)

Spec: `step-O-site-operator-spec-r2.1.pdf` (owner's copy; `.txt` is a text extraction for search). Checked against
main `5f330572`, `claude/quant-step1-specs` (Step R r3.2, governance D-38..D-48), and the open narrative PRs
(337, filler parts 1-2, A-VEN-1 branch). Lean single-pass validation at the owner's request (no subagents).

**Gate: CONDITIONAL.** Architecture, invariants, phases and acceptance criteria are sound and testable. Two
conflicts with earlier owner decisions (V1, V2) are resolved by keeping the owner's 19-12-26 decisions (the owner
can reopen them), and five corrections (V3-V7) go into r2.2 before PLAN of any phase. Phase O-0 spikes may start now: they are read-only and do not depend on V1-V7.

## Findings

| # | Severity | Finding | Fix |
|---|---|---|---|
| V1 | Conflict (resolved: 19-12 decision kept) | **Gemini.** OD-O8 = NOT NOW, and r2.1 syncs Step R d4 to disable Gemini. But the owner chose Gemini free for Step R on 19-12-26 (Q3, recorded in Step R r3.2 d4 and D-48). The OD-O8 answer was a reviewer recommendation and silently overrides that decision. | Keep Step R d4 as decided 19-12 (Gemini free as Step R's large-context reserve after the owner reads the AI Studio quota). OD-O8 means only "Step O does not depend on Gemini". Owner confirms. |
| V2 | Conflict (resolved: 19-12 decision kept) | **SambaNova.** r2.1 uses SambaNova free as overflow #3 (+40 RPD). Step R r3.2 d4 records "SambaNova: not used" (owner, 19-12-26, Q3). | Remove SambaNova from Step O (capacity is 343/day without it, 3.7x peak), or owner re-opens Q3. |
| V3 | Correction | `PROVIDER_HOSTS` in `llm_client.py` is `("api.cloudflare.com", "api.groq.com")`; the provider-host guard (D-PLAN-7) must gain each new host in the same PR. r2.1 lists new providers without the guard change. | Add to O-1 files: `PROVIDER_HOSTS` + guard test update, one host per approved provider. |
| V4 | Correction | `defillama_map.json` does not exist. DefiLlama mapping is `api/data/attention/defillama.py` (matches `gecko_id` in the protocols and chains directories, cached). | Fix the baseline row and section 3.3. |
| V5 | Correction | **mention_aliases bitemporality.** Mention scores are counted at collection time; a replay does not re-match text. The as-of record is provenance (which aliases produced a stored count), not a replay input. Switching `registry.strict_points` callers to `get_mapping_as_of` for aliases changes nothing and adds risk. | Keep `mention_aliases` bitemporal for provenance and the coverage table only; drop it from the scoring caller list. `pair_identity` and `dex_contracts` stay as written. |
| V6 | Correction | **Privilege split before O-4.** O-0..O-3 run on the Windows PC, where the 4-unit split (network isolation, no secrets in the test unit) cannot be enforced as on systemd. r2.1 implies it holds throughout. | State the known gap: on Windows, separate scheduled tasks under one user, LLM keys only in the LLM task's environment; full isolation from O-4 (laptop). Step R R4b (sandboxed patches) must not start before the laptop. |
| V7 | Correction | **Step R budget rows.** r2.1 gives Step R 18 calls/90K on gpt-oss-120b plus 12 on qwen for gate 5; Step R r3.2 d4 says diagnosis 30 req/80K, triage 40 req on gpt-oss-20b, review 30 req/60K on qwen. | Write the D-48 amendment table (old row, new row) in r2.2 so both specs show the same numbers. |

## Checks that passed

- Invariants O-INV-1..6 match D-2, D-31, D-41, D-42, D-46 and the owner's 0 USD rule; no paid path, no owner PII in
  headers (repo URL as contact), no web POST on the plain-http site.
- Paths exist on main: `coin_ledger.py`, `api/analytics/attention/universe_classes.py`, `web_evidence.py`,
  `registry.strict_points`, `cache.py`, `budget_shares.json`, `discovery_v4.json`, `PAIR_TRADING_CLOSED_CODES`,
  `api/tests/pair_trading/no_verdict.py`. New files are listed as new.
- Code facts from the r1 review are correct in r2.1 (exit rule, Monid ~95/200, OKX OI-only approval, Pair Trading
  bars Binance/Bybit spot only, filler status, A-VEN-1 on a branch).
- Capacity math adds up (170 + 48 + 55 + 70 = 343 calls/day; 3.7x the 92-call peak) and does not rely on cached-token
  exemption (S3 checks it).
- Daily cap limits LLM work only; admission and A-CAND-1 never wait (AC-O-13 math 3+3+2 / 5+3 correct).
- Graduation: replay of owner-approved history plus a live soak (≥ 3 live coins) gives reachable floors. Note for
  PLAN: replay uses today's evidence, so it flatters accuracy; the live soak and the 14-day reversal breaker cover it.
- Venue gate is terms + EU reachability + data quality; no hard-coded bans; unverified venue coverage marked
  [SPIKE S1].
- D-49 is the next free governance id (D-38..D-48 used).
- Every phase ships alone and has its own AC range.

## Next

1. r2.2 applies V1-V7 (convert to Markdown at the same time so later edits are diffable).
2. Phase O-0 spike script (`api/scripts/step_o_spikes.py`, read-only) can be written and run now.
