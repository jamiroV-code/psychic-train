---
name: spec:step-o-site-operator-r2.3
description: "Step O r2.3 = r2.1 (step-O-site-operator-spec-r2.1.pdf) plus these amendments. Where they differ, this file wins."
date: 22-12-26
status: DRAFT r2.3 (22-12-26 recheck W1-W14 applied; owner answers of 22-12-26 recorded; spikes S1, S5 and S7 run, S2 and S3 run too: Groq passes, Gemma 4 fails so Qwen stays primary; the S4 terms review and S9 are open and block the PLAN of O-2)
---

# Step O r2.3: amendments to r2.1

Read r2.1 first, then this file, then `step-O-audit-amendments_22-12-26.md` (A17-A23), which wins where they differ. This file replaces only the parts named below. Source of each change: the r2.1 validation
(`validation-step-O-r2.1_21-12-26.md`, V1-V7), the code-grounded review from the owner's PC (C1-C5), and the 22-12-26
recheck of r2.1 + r2.2 against main `40987387` (W1-W14, `validation-step-O-r2.3_22-12-26.md`). r2.3 replaces r2.2.

## A0. Owner answers of 22-12-26

- **Providers:** Step O uses **Cloudflare and Groq only**. No SambaNova, no OpenRouter, no Gemini.
- **Calibration:** no automatic weight calibration for now. Results are displayed only; revisit after several weeks of
  real data from after 27-01-2027. `mod_calibration` stays out (r2.1 8.2).
- **Order:** spec recheck and read-only spikes now; building Step O starts only after Step R phase R1 is planned or
  underway.
- **D-49 approved** (12:00 UTC, decision card): the rules that let Step O add and maintain coins itself. Free AI only, one
  daily digest instead of a card per coin, only the owner can undo. The text is r2.1 8.1 as amended here (no SambaNova,
  no Gemini change). OD-B5 and OD-B16 are superseded.
- **D-48 split** (A6) approved; on an outage day Step R may borrow Step O's Cloudflare quota.
- **Monid (replaces OD-O6 = NO):** the owner wants the free daily calls used, not left over ("more data is better",
  22-12-26). PR 344 (open on 22-12-26) sets: TikTok up to 100 calls a day (every coin at rank 1-100, daily), Reddit 90
  (50 subreddits), at most 45 an hour and 190 of the free 200 a day in total. Step O sets no Monid number of its own: the rotation and caps are those in the narrative
  collectors on main. Read "<= 45 calls/day", "ranks 1-100" and "95/200" in r2.1 (0.3, 3.3, O-0, AC-O-5, OD-O6) that way.
  AC-O-5 reads: at most 190 calls a day in total and `maxCost: 0` on every call. Step O adds no Monid calls: there is no
  room left inside the 190. [PLAN VERIFY] these figures once PR 344 is merged.
- **Gemini reserve** is wired for Step R only and stays off until the owner has checked the AI Studio free limits and
  the EEA terms.

## A1. LLM providers (V1, V2): the owner's 19-12-26 decisions stand

- **Gemini free stays Step R's reserve** exactly as Step R r3.2 d4 says (owner Q3, 19-12-26; D-48). OD-O8 = NOT NOW
  means only: Step O does not use or depend on Gemini. Remove every r2.1 change to Step R d4 about Gemini.
- **SambaNova is not used** (owner Q3, 19-12-26). Remove it from section 2 (provider matrix, overflow rows) and from
  S6. Step O capacity is 295 calls/day without Gemma (3.2x the 92-call peak, A16), with no overflow provider.
- **OpenRouter is not used either** (owner, 22-12-26). Remove the "Emergency Reserve #4" row from section 2.1. The guard
  on main already refuses `openrouter.ai` anywhere under `api/`.
- The same removals apply everywhere r2.1 repeats them: `SAMBANOVA_API_KEY` in 1.3; "+40 calls/day" in 0.1 and 2.2;
  spike S6 and every "if S6 shows a shortfall"; phase O-1 and the `llm_client.py` line in 8.3 ("SambaNova overflow");
  D-48 amendment item 2 in 8.1; phase O-3 and AC-O-23 ("Gemini disabled per OD-O8"). AC-O-23 reads: "Step O never calls
  Gemini; Step R's Gemini reserve follows Step R d4 and its own owner switch."
- OD-O8 row in section 10 reads: "NOT NOW for Step O. Step R keeps Gemini as decided 19-12-26."

## A2. Provider-host guard (V3)

`llm_client.PROVIDER_HOSTS` is `("api.cloudflare.com", "api.groq.com")` and is pinned by the D-PLAN-7 guard. Step O
adds no new host.

**Conditions of the narrative thread's sign-off on the O-1 change to `llm_client.py` (22-12-26):**

1. The existing onboarding bot tests pass with no edits to their assertions, and the Cloudflare budget numbers stay as they
   are (9,000 neurons a day).
2. The per-model ledger is a separate budget key from the narrative Monid, YouTube and Neynar keys in
   `budget_shares.json`.
3. No network call at import time. The Gemini host is refused by default, with a test that guards it.

PRs 343 and 344 merge before O-1 starts.

**How O-1 meets condition 1.** `test_llm_onboarding_settings.py` pins the enabled providers in `llm_onboarding.json` to
Qwen and gpt-oss on Cloudflare, so swapping in Gemma or enabling Groq there would change an assertion. Therefore:

- `llm_onboarding.json` keeps its provider list. The gateway's models (Gemma, clef-2, the three Groq models) and the
  provider chain per module go in a new settings file, `api/data/llm_gateway.json`. Step O modules use those chains.
- OD-O4 (Gemma as primary) applies to Step O modules. Changing the existing bot's own primary model is a later, separate
  change, agreed with the narrative thread.
- Raising the validator's `daily_call_budget` limit (100 today; the gateway needs 122 on Cloudflare, 170 with Gemma) is allowed: no test
  asserts that limit. The bot's own budget of 20 calls a day stays.
- The bot and the gateway spend the same Cloudflare quota, so they must count neurons in one shared counter, safe across
  processes. Where it lives (today's `budget.json` or `llm_buckets.sqlite3`) is [PLAN VERIFY].

New acceptance criterion **AC-O-29** (O-1): conditions 1 to 3 hold, and a simulated day with both the bot and the gateway
running stays at or under 9,000 neurons in total.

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

| Groq model (free, per account) | Step R r3.2 d4 (old) | new split (approved 22-12-26) |
|---|---|---|
| openai/gpt-oss-120b | diagnosis + patch 30 req / 80K tokens | Step R 18 calls; Step 8 18; Step 8A 12 (total ≤ 195K TPD) |
| openai/gpt-oss-20b | triage 40 req / 60K tokens | Step R triage 20 calls; Step O fallback 50 (total ≤ 196K TPD) |
| qwen/qwen3.8-27b | independent review 30 req / 60K | Step R review 12; Step O cross-check 25; Step 8/8A overflow 10; reserve 8 |
| Gemini free | large context / Groq exhausted | unchanged (Step R only) |

Step O's routine work runs on Cloudflare Workers AI (≤ 9,000 neurons/day), which Step R does not use. One shared
SQLite ledger in `llm_client` enforces every row (per-model 60 s TPM/RPM and daily TPD/RPD). No system can borrow
another's share, with one exception: the outage-day rule below. Under shortage the queue order is Step R L2 (P1) before Step O work (P2-P5).

Outage day (r2.1 2.2 counts Step R L2 at 30 calls): Step R's reserved 18 on gpt-oss-120b plus the 8-call qwen
reserve give 26 on Groq; the rest comes from Step O's Cloudflare share, which a P1 episode may borrow (the distilled
bundle fits the Cloudflare models' context). No overflow provider is used (A1). If all of that is spent, the episode
waits for 00:00 UTC as `repairing (quota)`; L0-L1.5 keep running.

## A7. Baseline status (C1, W5): main `40987387`, 22-12-26

| Piece | Status |
|---|---|
| PR 337 (Bybit/OKX OI, A-OI-1, DuckDB cache fix) | merged 21-12 |
| PR 341: filler parts 1 and 2 (DEX contracts, GitHub repos), A-GH-1, A-CAND-1 | merged 22-12 |
| PR 342: A-VEN-1 and filler part 3 (coverage table) | merged 22-12 |
Every prerequisite of phase O-0 is on main. Read each "waiting on PR #337", "not started" and "on branch" in r2.1 (0.2,
3.1, 3.3, 5.3, 7.2, 7.3, 9.2) as merged. `/system/operator` links to the coverage table instead of building a second one.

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
  within 10 % of the reference price (`dex_pools.LIQUIDITY_FLOOR`, `PRICE_TOL = 0.10`). This closes the
  [PLAN VERIFY] marks in 0.2 and 3.3.

## A10. Spike script

`api/scripts/step_o_spikes.py`: read-only; writes no data, state or overlay files; at most one call per probe; prints
one Markdown summary; never imported or run by tests or CI (guard `test_step_o_spikes_are_never_imported`). It is the one
named exception to the provider-host guard (D-PLAN-7): it sends one probe per model and keeps no budget state.

- 22-12-26 fixes: PEARL's CoinGecko id is `pearl-2` (not `pearl`); M (Kraken), PI (Gate), Binance and Bybit were
  missing from S1; Coinbase candles get `start` and `end`; a 200 answer that carries an error shows the venue's text.
- New probe `SR` runs Step R's S1 (its six URLs) and checks that the body holds data.
- S2 sends one synthetic class case per model; the 11-case replay runs at PLAN on recorded outputs.
- S2 calls clef-2 through its own endpoint (`/ai/run/...` with typed questions; it has no chat endpoint or JSON schema).
  So the OD-O4 shadow test needs a second request shape in `llm_client`. S2 and S3 allow 1,500 answer tokens, because
  these models reason first and 300 could cut the answer off.
- S5 matches on exact names only. The resolver in 3.3 matches on the official homepage (P856), so S5 is an indication of
  the hit rate, not the acceptance test; AC-O-4 is measured at PLAN.
- S4 (terms) is a browser checklist for the owner. S6 is dropped (A1).

## A11. Prices the daily snapshot does not hold (W1, W2)

r2.1 (3.2 layer 3, 4.2, AC-O-1, AC-O-19) assumes the stored top-120 snapshot has daily prices and 30 days of history. It
has neither: `fetch_top100_markets` stores id, symbol, name, rank, market cap and volume, and `universe_store` keeps 14
snapshots. Replace with:

- **Daily reference price.** The same CoinGecko answer already contains `current_price`. O-0 stores it: `price_usd` on
  each snapshot row (old rows without it still load) and one append-only daily series per coin id, first write wins, in a
  new store registered like the others. 0 extra calls. `daily_reference_only` reads this series. It starts on the day
  O-0 goes live; earlier days stay missing.
- **vol_30d.** The classifier already fetches 30 days of daily prices once per new coin (`fetch_price_stats`,
  `PRICE_DAYS = 30`) and keeps only min, max, day count and last price. O-0 adds `daily_std` to those numbers. It needs at
  least 10 days, else `vol_unavailable`.
- **AC-O-1** reads: "0 CoinGecko calls more than main makes today" in place of "0 `/market_chart` calls".
- **Replay (7.1).** "Full stored top-120 history" is 14 snapshots. The class replay uses the onboarding ledger and its
  daily logs (from 02-11-26) with their stored class evidence.

## A12. Class filter details (W3, W4)

- **One classifier.** The rules live in `api/data/attention/coin_class.py` (`classify`); `universe_classes.py` only
  applies the result. Class filter v2 extends `coin_class.py`.
- **Category names, not slugs.** Coin evidence holds CoinGecko display names ("Liquid Staking"), while r2.1 lists slugs.
  O-0 maps names to a closed exact-match list. This also replaces today's substring match, where "liquid staking" catches
  governance tokens such as ETHFI and LDO.
- **Layer 3 text rule.** r2.1 runs the word list over 800 characters of description. "Staked", "fund" and "treasury" are
  normal words there, so ordinary coins would need two models to agree before they are included. The word list applies
  to **name and symbol only**; the description goes into the evidence for the models. Symbols are also checked with
  today's unanchored `USD|EUR` rule, because r2.1's word boundary misses "SoFiUSD".
- Layer 2 host `stablecoins.llama.fi` is already read by the site for liquidity data. O-0 adds its narrative use to the
  host budget. That DefiLlama lists SOFID, EURCV and EURC is [PLAN VERIFY].

## A13. Venue terms already decided by the owner (W6, W7)

- **OKX spot cannot be the first price source as written.** The owner rejected two OKX feeds (08-12-26 and 09-12-26)
  because OKX's API Agreement 9.4 forbids display; open interest was approved as collect only. Pair Trading prices are
  displayed. OKX moves to the end of the rollout and stays out unless S4 finds that the terms changed.
- **Kraken is already approved** for collect, retain and display as the USD conversion fallback (`kraken-spot`, 20-11-26)
  and has a host budget (10 requests a minute). It needs a wider purpose and budget, not a first approval.
- New order: 1. Kraken (WBT), 2. Gate (GT, RAIN, PI; if its terms allow display), 3. Coinbase (PEARL), 4. OKX (LEO;
  blocked by the display rule). LEO, BGB, BDX and M stay on the daily reference price.
- The batched terms card (4.3) lists only venues that passed S1 and whose terms allow display.

### A13b. Perp open interest for coins the four current venues do not list (owner, 22-12-26)

Nine universe coins have no perp on Binance, Bybit, OKX or Hyperliquid: LEO, WBT, BDX, PEARL, RAIN, BGB, GT, HTX and NEXO.
Their open interest shows "no market". The owner left closing this gap to Step O ("Leave it to Step O").

- **Scope:** phase O-2 also covers perp open interest from **Bitget, Gate, Bitfinex and WhiteBIT**. The venue gate in r2.1
  4.1 applies: terms, reachable from the owner's home, data quality.
- **New spike S9** (read-only, owner's PC, before the O-2 PLAN): per venue and coin, does a perp exist, does its open
  interest endpoint answer without a key, in which unit, and how far back does its history go. Which venue lists which
  coin is not known yet [SPIKE S9].
- **Match rule:** the same scale-adjusted price check as the current venues (r2.1 3.3), so a wrong ticker is never used.
- **Terms:** these feeds go on the one batched card (4.3), each marked collect-only or displayable.
- A coin with no perp on any approved venue keeps "no market"; its other weights are rescaled. It is never shown as 0.
- **AC-O-31** (O-2): each of the nine coins either has open interest from an approved venue or states "no market" with the
  venues checked.

## A14. Graduation without enough cases (W8)

`dead_channel_retire`, `github_llm_verified` and `tier2_pair_identity` have no replay history (7.1), and too few live cases
to reach 15 or 20 soon (about eight Tier-2 coins exist). They stay `card_only` until the count is reached. The count is
never lowered, and phases O-3 and O-4 do not wait for them.

## A15. Small corrections (W9-W14)

- `coin_onboarding.json` modes are `shadow` and `enforce`. Read "promote to live" (7.3, O-2, AC-O-21) as `enforce`.
- Kraken "has no sources.json row" (4.2) is wrong, see A13.
- `maxCost: 0` on Monid calls is added by PR 344, so it is no longer O-0 work once that is merged. S7 confirmed that Monid accepts the field.
- D-49 is approved (A0), so the "D-49 approved" dependency of O-1 (9.2) is met.

- **Ranks 121-150 (OD-O7, W13).** The daily call fetches 120 coins (`MARKETS_ROWS`). O-0 raises it to 150 in the same
  call; the ledger, scoring and Pair Trading readers must ignore ranks above 120, with a test for each.
- **Class check in O-0 (W14).** Two model families are already enabled on Cloudflare (`qwen3.8-27b`, `gpt-oss-120b`), so
  O-0 uses those and does not wait for the O-1 gateway. A two-model class check uses both of a coin's calls
  (`per_coin_call_cap` is 2), so O-0 raises that cap to 4. The daily limit of 20 calls stays.

## A16. Spike results

Run on the owner's PC over the home connection, 22-12-26 11:15:51 to 11:16:14 UTC, one run, script commit `c8cd6f92`.

**SR (Step R S1):** all six answered HTTP 200 with data: Bybit linear (3 candles), OKX swap (3), Kraken (721), Coinbase
Exchange (350), Treasury (1), NY Fed (15). No geo-block seen that day; Bybit's announced EEA limits can still come later.

**S1 (venue candles, limit 1.0 % against CoinGecko):**

| Venue | Coin | Candles | Deviation | Result |
|---|---|---|---|---|
| OKX | PI | 24 | 0.14 % | pass |
| OKX | LEO | 24 | 0.00 % | pass |
| Kraken | WBT | 721 | 0.13 % | pass |
| Kraken | M (`MUSD`) | 1 | - | fail: one empty candle (time 0, price 0), so no usable market |
| Coinbase | PEARL | 24 | 0.08 % | pass |
| Gate | GT | 24 | 0.49 % | pass |
| Gate | RAIN | 24 | 0.13 % | pass |
| Gate | PI | 24 | 0.05 % | pass |
| Gate | BDX | 24 | 6.70 % | fail: stays on the daily reference price |
| Binance | APT | 24 | 0.37 % | pass |
| Bybit | APT | 24 | 0.14 % | pass |

One reading per market. The verifier in 3.3 still runs its own checks before a market is used. BGB was not probed.

**S5 (Wikidata):** HTTP 200 with the repo URL as contact, which confirms A9. 149 crypto items have an English article;
27 of 119 snapshot coins match on exact name. This is a rough lower figure, see A10; most coins may have no article.

A second run about a minute later (11:16:41 to 11:17:31 UTC, script commit `9276cc88`) gave the same S1 and SR picture; BDX
was 6.78 % off again. (PEARL failed there only because that version had the wrong CoinGecko id.) It also ran:

- **S7 (Monid):** `/free/tiktok/search` with `maxCost: 0` answered HTTP 200, cost 0 USD, status COMPLETED. The refusal of a
  paid route is not tested.
- **S2, clef-2:** HTTP 200, right answer (stablecoin, 0.99), 223 tokens, 4.87 neurons, as the price list predicts.
- **S2, Gemma 4:** no answer within the script's 25 seconds.

A last run at 13:08:40 to 13:09:33 UTC (script commit `9e1c1cb2`, owner's stored keys, one try per model, 240 seconds):

| Model | HTTP | Answer | Tokens in/out | Limits seen |
|---|---|---|---|---|
| Cloudflare gemma-4-26b-a4b-it | 200 | **fail:** cut off at the 1,500-token cap, no valid JSON | 97/1500 | 41.79 neurons |
| Groq gpt-oss-120b | 200 | valid, right class | 224/70 | 100 requests a day, 8,000 tokens a minute |
| Groq qwen3.8-27b | 200 | valid, right class | 121/271 | same |
| Groq gpt-oss-20b | 200 | valid, right class | 224/60 | same |

- **S3 passes** for strict JSON, requests a day and tokens a minute on all three. Not visible in the headers: 200K tokens a
  day, 10 requests a minute, and whether cached tokens count. Those stay as documented; the ledger enforces them.
- **OD-O4: S2 did not pass, so the switch to Gemma does not happen.** By the owner's rule Qwen (`qwen3.8-27b`) stays primary.
  Capacity is then the fallback mix in 2.2: 32 Qwen + 90 gpt-oss-20b calls on Cloudflare + 173 on Groq = 295 a day, 3.2x
  the 92-call peak. Read 343 in r2.1 (0.1, 2.2) as 295. Two-model checks
  use Qwen and gpt-oss; every "gemma-4" task in r2.1 runs on Qwen, with gpt-oss as fallback.
- **Gemma may be tried again at the O-1 PLAN** with thinking switched off (`chat_template_kwargs`, listed on Cloudflare's
  model page; the effect is untested). It becomes primary only after it passes the 11-case replay.

**Still open:** S4 (the owner's terms review) and S9 (perp open interest venues), both for O-2.
