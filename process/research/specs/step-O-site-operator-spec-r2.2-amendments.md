---
name: spec:step-o-site-operator-r2.2
description: "Step O r2.2 = r2.1 (step-O-site-operator-spec-r2.1.pdf) plus these amendments. Where they differ, this file wins."
date: 21-12-26
status: DRAFT r2.2 (validation findings V1-V7 applied; owner decisions OD-O1..OD-O8 locked with the V1/V2 clarification)
---

# Step O r2.2: amendments to r2.1

Read r2.1 first; this file replaces only the parts named below. Source of each change: the r2.1 validation
(`validation-step-O-r2.1_21-12-26.md`, V1-V7) and the code-grounded review from the owner's PC (C1-C5).

## A1. LLM providers (V1, V2): the owner's 19-12-26 decisions stand

- **Gemini free stays Step R's reserve** exactly as Step R r3.2 d4 says (owner Q3, 19-12-26; D-48). OD-O8 = NOT NOW
  means only: Step O does not use or depend on Gemini. Remove every r2.1 change to Step R d4 about Gemini.
- **SambaNova is not used** (owner Q3, 19-12-26). Remove it from section 2 (provider matrix, overflow rows) and from
  S6. Step O capacity is the base 343 calls/day (3.7x the 92-call peak), with no overflow provider.
- OD-O8 row in section 10 reads: "NOT NOW for Step O. Step R keeps Gemini as decided 19-12-26."

## A2. Provider-host guard (V3)

`llm_client.PROVIDER_HOSTS` is `("api.cloudflare.com", "api.groq.com")` and is pinned by the D-PLAN-7 guard. Step O
adds no new host. Phase O-1 files list: no host change; the Cloudflare model swap (OD-O4) is a settings change in
`api/data/llm_onboarding.json` plus the guard tests that pin model names.

## A3. DefiLlama mapping (V4)

There is no `defillama_map.json`. The live resolver is `api/data/attention/defillama.py`: it matches the coin's
CoinGecko id against `gecko_id` in DefiLlama's protocols and chains directories (cached). Replace the r2.1 baseline
row and section 3.3 row accordingly; behaviour unchanged.

## A4. Bitemporal fields (V5, C3)

- `pair_identity` and `dex_contracts`: bitemporal with `get_mapping_as_of`, callers as in r2.1 section 5.1.
- `mention_aliases`: mentions are matched at collection time and stored as counts; scoring replays read counts,
  never re-match text. Store the effective window for audit and the coverage table only. Do not switch
  `registry.strict_points` or other scoring callers. AC-O-12 covers `pair_identity` and `dex_contracts` only.

## A5. Privilege split timing (V6)

On the Windows PC (phases O-0 to O-3) the split is: separate scheduled tasks under the owner's user; LLM keys only in
the LLM task's environment; the apply task holds no LLM key. Network isolation and a secret-free test unit exist
only from O-4 on the Debian laptop. Step R R4b (sandboxed LLM patches) does not start before O-4. AC-O-28 applies
from O-4.

## A6. Step R budget amendment table (V7, [STEP-R SYNC], D-48 amendment)

| Groq model (free, per account) | Step R r3.2 d4 (old) | r2.2 (new) |
|---|---|---|
| openai/gpt-oss-120b | diagnosis + patch 30 req / 80K tokens | Step R 18 calls; Step 8 18; Step 8A 12 (total ≤ 195K TPD) |
| openai/gpt-oss-20b | triage 40 req / 60K tokens | Step R triage 20 calls; Step O fallback 50 (total ≤ 196K TPD) |
| qwen/qwen3.8-27b | independent review 30 req / 60K | Step R review 12; Step O cross-check 25; Step 8/8A overflow 10; reserve 8 |
| Gemini free | large context / Groq exhausted | unchanged (Step R only) |

Step O's routine work runs on Cloudflare Workers AI (≤ 9,000 neurons/day), which Step R does not use. One shared
SQLite ledger in `llm_client` enforces every row (per-model 60 s TPM/RPM and daily TPD/RPD); no system can borrow
another's share. Under shortage the queue order is Step R L2 (P1) before Step O work (P2-P5).

Outage day (r2.1 2.2 counts Step R L2 at 30 calls): Step R's reserved 18 on gpt-oss-120b plus the 8-call qwen
reserve give 26 on Groq; the rest comes from Step O's Cloudflare share, which a P1 episode may borrow (the distilled
bundle fits the Cloudflare models' context). No overflow provider is used (A1). If all of that is spent, the episode
waits for 00:00 UTC as `repairing (quota)`; L0-L1.5 keep running.

## A7. Baseline status (C1)

| Piece | Status 21-12-26 evening |
|---|---|
| PR 337 (Bybit/OKX OI, A-OI-1, DuckDB cache fix) | merged |
| Filler parts 1 and 2 (DEX contracts, GitHub repos, A-GH-1, A-CAND-1) | in PR (live after merge + PC restart) |
| A-VEN-1 (exchange rule dropped, tags, SOFID/EURCV/EURC/JAAA reclassed) | in PR next |
| Filler part 3 (coverage table) | not built |
Phase O-0 does not list merging A-CAND-1 or A-VEN-1 as its own work; they are prerequisites.

## A8. Bulk-event example (C2)

The 8 A-VEN-1 coins are existing ledger members that the exchange rule hid; they need no coin cards and are not a
bulk onboarding event. AC-O-13 and section 5.1 use a hypothetical day with 8 new entrants instead (3+3+2 in O-0,
5+3 from O-1).

## A9. Small consistency fixes (C4, C5)

- Wikidata/Wikimedia contact: the public repo URL (`github.com/jamiroV-code/psychic-train`, public) is the contact;
  S5 confirms the request is accepted.
- `daily_reference_only` ships in **O-0** (cheap; fills Pair Trading's daily price for coins without an approved
  spot venue at once). Remove it from O-2 in the phase table.
- "Step 2 Catalog executable=false" is marked [STEP-2 SYNC]; until Step 2 exists the flag lives in the identity
  overlay and bar-store responses (r2.1 section 4.2).
- DEX rule (filler PR 1): contract from CoinGecko `platforms`, DexScreener pool liquidity ≥ 50,000 USD and pool price
  matching CoinGecko; exact tolerance [PLAN VERIFY].

## A10. Spike script limits (S1-S8)

`api/scripts/step_o_spikes.py`: read-only; writes no data, state or overlay files; at most one call per probe;
S2 sends one synthetic class case per model (the full 11-case replay runs at PLAN on recorded outputs); S4 stays a browser checklist for
the owner; prints one Markdown summary; never imported or run by tests or CI (guard
`test_step_o_spikes_are_never_imported`). It is the one named exception to the provider-host guard (D-PLAN-7):
it sends one probe per model and keeps no budget state, so it cannot go through `llm_client`'s persisted budget.
