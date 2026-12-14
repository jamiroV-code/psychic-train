# Zero-cost narrative pipeline: INNOVATE for P1 (keyless sources)

- **Phase:** INNOVATE, program phase P1. This document makes approach decisions only; it contains no code. PLAN turns the decisions into steps.
- **Date and status:** 15-12-26. **Approved** by the owner on 14-12-26 at 23:21 UTC: all 4 pins, plus 5 catches for PLAN (see "Owner approval and pins").
- **Inputs:**
  - Program SPEC v2.2 (READY, 09-12-26), sections In Scope P1, FR-2 to FR-4, FR-10 to FR-14, FR-17, FR-18, PL-1, PL-2, PL-4 to PL-6, PL-11, PL-12, B6 and B7.
  - RESEARCH v2, sheets S-01 to S-05 and S-07.
  - INNOVATE-P0 and its barrier contracts B1 to B9.
  - Code read at the P0 head `claude/narrative-p0-foundation` 82248480 (PR #297, not yet merged). P1 builds on that head.
- **Strategy:** sequential, one author, few agents (the owner's token rule). This differs from P0, which used three innovate agents and a barrier. The P0 contracts already fix most of the shared names.

## Facts that shape P1 (found in the code)

1. **Backfill never moves a gate date.** P0's B5 counts only clean points toward the history gate (known at the time, not backfilled), and AC-7 keeps backfilled values out of calibration.
   - So `?before=` paging for Telegram and the Binance metrics archive (G-30) can only fill charts.
   - Each source's gate clock starts on its first live day after the owner switches it on.
   - Conclusion: what matters for the dated timeline (B12, earliest 22-12-26) is how soon each source ships and is switched on, not its backfill.
2. **One Hyperliquid call already returns everything P1 needs.**
   - `hyperliquid_narrative_adapter.fetch_daily_market_snapshot` makes one `metaAndAssetCtxs` call (weight 20). It already feeds `hyperliquid_volume`.
   - The same answer carries open interest, funding and `dayNtlVlm` for every perp.
   - These are rolling values, so they fall under the spacing rule (P0-2.5).
3. **The perp-market lists already exist.** Slice B's `tradeable_markets` and `venue_lists` hold the Binance, Bybit and Hyperliquid spot and perp lists per day.
   - "No perp market on either venue" (FR-4 not applicable) can be read from them.
   - No new perp map file is needed.
4. **Contracts and repos are already approved in Telegram.** Slice B's PC-local overlay `coin_metadata.json` (`llm_onboarding_overlay.py`) holds up to 12 contracts and 8 repos per coin, each approved on the coin's card.
   - That overlay is the DEX map (PL-11).
   - No repo map file is needed, which keeps the "zero manual JSON edits" mandate.
5. **The API has no HTML or XML parser dependency.**
   - `beautifulsoup4` exists only in the optional `xreader` group.
   - The import-boundary guard keeps network and scraping imports out of API code.
   - Standard-library `html.parser` and `xml.etree` are available without a dependency change, which would be RT4.
6. **The ledger is keyed by host today.**
   - `budget_shares.json` has 24 host rows, including `fapi.binance.com` and `api.hyperliquid.xyz`.
   - P0 added `utc-day`, `halt`, caller tags and `LedgerPacer`.
   - Binance's futures-data limit (1,000 requests per 5 minutes) is a second limit on the same host, so it needs its own key.
7. **An owner switch already exists.** The X and Reddit launcher steps are off by default through the creator pause in `api/scripts/social_gate.py`. They log "skipped: disabled by owner".
8. **The v3 freeze runs first** (launcher step `default`). New collection steps therefore never change a v3 record, and no v3 weight names a P1 source.
9. **P0's catalog entries for the new ids are placeholders.**
   - `source_catalog.py` lists all seven P1 and P2 ids with `in_v3=False`.
   - `perp_oi` names a single store, but the slot is per venue (Q3c).
   - `dex_activity`, `perp_oi` and `news_gov` carry `fetch_side="github"`, which D-36 retired.
   - P1 corrects these entries. This is safe because v3 never reads them.

## Decisions

### P1-0. Split P1 into three slices

| Id | Decision (chosen) | Rejected, and why |
|---|---|---|
| P1-0 | Each slice gets its own PLAN, PVL, envelope, PR and independent review, in this order:<br>**P1a market** (`perp_oi`, `dex_activity`, Hyperliquid volume as a context fact)<br>**P1b voices** (`telegram_channels`, `news_gov`)<br>**P1c backfill and extras** (Binance metrics archive beyond BTC and ETH, DefiLlama `/overview/fees` and `/overview/dexs` as context)<br>P1a goes first because it needs no parser, no curated list and no matcher. Its two sources hold 26 of the v4 weight, and DEX and Hyperliquid OI are forward-only. | One P1 PR: about twice P0's size, which delays the first live day, and every week of delay moves the gate dates a week. One phase per source: five PVL loops and five reviews, too costly. Voices first: they need the parser, the curated lists (Q10) and the zero rule before anything can be collected. |

### Piece 1: where and how collectors run (all slices)

| Id | Decision (chosen) | Rejected, and why |
|---|---|---|
| P1-1 | **Attention launcher steps, one per source:**<br>Each step goes after `pit` and before `reddit`, is non-fatal, has a time budget (FR-14; out of time means "partial" and the pass continues), and has a fixed one-line summary.<br>A step moves to a night slot only if the measured morning pass (H-03) does not fit before the 08:00 digest.<br>The launcher source-set pin moves in the same change (G-36). | Supervisor night datasets now: these sources need no keys, and a fixed 07:40 run suits the spacing rule. A night slot adds a handler, a tumbling budget and a second schedule for no gain. One combined step: one failure would hide another. |
| P1-2 | **Owner switch and terms record:**<br>Extend the `social_gate.py` creator pause to one switch per new source, off by default.<br>A switch can only turn on when a terms record exists for that source (A-02, FR-18).<br>Each run logs "skipped: disabled by owner" while the switch is off. Switching on is one-time setup (outside the mandate's recurring decisions). | A new switch file (a second mechanism). A Telegram command: bot scope for a one-time step. "On by default": breaks $0 and terms (A-02). |
| P1-3 | **Requests:** every request goes through `http_retry` with P0's `LedgerPacer`, so retries and empty answers count. New ledger keys, in the phase that needs them:<br>P1a: `binance_futures_data` (any 300 s at most 1,000; reads `X-MBX-USED-WEIGHT-1m`), the existing `api.hyperliquid.xyz` row, and `dexscreener` (60 a minute).<br>P1b: `telegram_preview` (spacing 2 s, UTC day at most 1,500) and `discourse` (50 per 10 s).<br>A 418 or 429 halts the key until 00:00 UTC (P0 `halt: "utc-day"`). | The perp `transport` for REST (PL-12 says reuse it): it has no ledger hook, so requests would go uncounted. P1 keeps the perp archive reader (P1c) and the "attention store only" boundary, and records this as a deviation from PL-12. |
| P1-4 | **Registration (FR-18, B6), one set per source:**<br>A corrected catalog entry: `perp_oi` stores become `perp_oi_binance` and `perp_oi_hyperliquid`, and `fetch_side` becomes `pc_side`.<br>A `StoreSpec` per store with `evidence_required=True`.<br>A `DatasetSpec` that is `enabled=False` and has no handler (launcher-run, like `attention_discovery`).<br>A probe record through `record_probe` after `verify`, and a sources panel row. | Registering only in the catalog: the sources panel, freshness and probe records would not see the source. |

### Piece 2: P1a market sources

| Id | Decision (chosen) | Rejected, and why |
|---|---|---|
| P1-5 | **`perp_oi` per venue:**<br>**Binance** comes from `/futures/data/openInterestHist?period=1d`, a closed UTC day stored under its own date. Yesterday's row is live; older rows are `backfilled`.<br>**Hyperliquid** comes from the single `metaAndAssetCtxs` call, as a rolling value with `window_end_utc` in the evidence `extra{}` (B3, spacing rule).<br>**Scoring:** the sub-weighted mean of each venue's own change (Q3c 50/50, V-19). It is scored in P3's v4 config, not in P1.<br>**Not applicable** when a coin has no perp on either venue, from `venue_lists`. | One summed-OI store: V-19 forbids the summed reading. Writing under the perp cache: D-33 and PL-12. |
| P1-6 | **Context facts, stored and never scored:**<br>Funding comes from the Hyperliquid call and from one Binance `premiumIndex` call covering all symbols.<br>The taker buy/sell ratio comes from one Binance request per coin.<br>Hyperliquid `dayNtlVlm` goes into a new context store `hl_volume_ctx`, with `window_end_utc`.<br>The existing `hyperliquid_volume` store is **not touched**, because v3 reads it. Q3b (it leaves the spot slot) takes effect in P3's v4 config. | Rewriting `hyperliquid_volume` to fix G-10: breaks v3 parity (B9). |
| P1-7 | **`dex_activity`:**<br>DexScreener `/tokens/v1/<chain>/<addresses>` in batches of up to 30, built from the **approved** contracts in `coin_metadata.json`, with a small fixed table from CoinGecko platform to DexScreener chain id.<br>Value: buys plus sells over 24 h, summed over the coin's pools with `liquidity.usd` of at least 50,000. Pools are deduplicated by pair address. The value is rolling, with `window_end_utc`.<br>The 50-transactions-a-day floor is the v4 breadth setting (P3).<br>Context facts: buy share and summed pool liquidity.<br>Not applicable when a coin has no approved contract; native coins such as BTC and XRP fall here. | CoinGecko's unverified platform list: unapproved data. GeckoTerminal first: kept as a later fallback behind its own switch (S-02). |

### Piece 3: P1b voice sources

| Id | Decision (chosen) | Rejected, and why |
|---|---|---|
| P1-8 | **Telegram transport (FR-17):**<br>`t.me/s/<channel>` with `?before=` paging and the honest User-Agent (guard 13).<br>A standard-library `html.parser` subclass extracts the message id, time, views and text. Text is matched, then discarded.<br>A layout canary on every run: a known, always-active channel must yield messages with an id and a time; otherwise the source goes into quarantine for the day.<br>A channel that disappears is reported, never silently dropped. | `beautifulsoup4` or `lxml`: a dependency change (RT4), and guard 14's spirit. Regex over HTML: brittle and silent on drift. The Bot API: guard 3, and it is not public reading. |
| P1-9 | **Voice value (FR-2, FR-11):**<br>Voice = channel. P0's `coin_matcher` and `effective_attention` give the A_eff per coin per closed UTC day from message timestamps.<br>Each 07:40 run reads every channel back past yesterday's 00:00 UTC.<br>The zero rule: 0 only when every listed channel reached the day start and the canary passed; otherwise the day is missing. Per-channel coverage is recorded. | Rolling 24 h windows: message timestamps allow closed days, which avoids the spacing rule. |
| P1-10 | **`news_gov` feeds, all keyless:**<br>RSS and Atom are parsed with `xml.etree` behind a size cap, and any DOCTYPE is refused.<br>Discourse forums come from `/latest.json`. Hacker News comes from Algolia `search_by_date`, about 2 pages a day matched locally, not one search per coin.<br>Voice: the outlet for RSS and newsletters, and the hashed user for Discourse and Hacker News.<br>Content type and shape are checked on every answer; a 200 that is not the expected shape counts as a failure.<br>The zero rule applies per feed. | One Hacker News search per coin: 150 calls instead of 2. GDELT and Bluesky: off per SPEC. |
| P1-11 | **Curated lists (Q10 A):**<br>The first Telegram channel list and the first feed and forum list are drafted in the P1b PLAN for the owner's approval.<br>They are stored as new PC-local approved overlays in slice B's `llm_onboarding_overlay` set.<br>Later additions and removals are proposed and approved in Telegram. | A repo JSON list: every change would be a PR, against the mandate. |

### Piece 4: P1c backfill and extras

| Id | Decision (chosen) | Rejected, and why |
|---|---|---|
| P1-12 | **Binance metrics archive (G-30):**<br>Extend `binance_bulk._market` from BTC and ETH to the perp universe, keeping the existing zip caps.<br>Write `sum_open_interest_value` into `perp_oi_binance` as `backfilled` rows only, before the first live day. These rows are chart history only (fact 1).<br>Telegram `?before=` backfill stays off. | Backfilling into the gate: AC-7 and B5 forbid it. |
| P1-13 | **DefiLlama `/overview/fees` and `/overview/dexs`:** stored as context facts. A 402 answer stops the call without a retry. The existing `defillama` daily-fees store is unchanged. | Scoring DEX volume: not in the v4 table. |

## Contracts carried from P0 (no change)

B1 to B9 apply as written. In particular:
- Every new store is `EVIDENCE_REQUIRED`, and the evidence row is written before the value (B4).
- `window_end_utc` sits in the evidence `extra{}` for rolling stores only: Hyperliquid OI, `hl_volume_ctx` and DEX (B3).
- Naming uses `collected_at`, `backfilled` and `method`; never `first_seen` (B8).
- There is no `discovery.json` edit. The new sources are scored only from P3's v4 config, so v3 stays byte-identical (B9).

## Risks carried into PLAN

| Risk | Mitigation |
|---|---|
| Morning pass overruns 08:00 | Time budgets per step; measure H-03 after P1a; move a step to a night slot if needed. |
| Binance 418 IP ban (hits the Pair Trading and screener hosts too) | Separate `binance_futures_data` key with halt until UTC day; stay under 1,000 per 5 min; read the weight header. |
| DexScreener `/tokens/v1` limit unconfirmed (BC-10) | Design at 60 a minute; P-05 probe before switch-on. |
| Telegram layout drift | Canary plus quarantine; parser fixtures from saved pages in tests only. |
| XML attacks in feeds | Refuse DOCTYPE, size cap, `xml.etree` only. |
| Shared ticker or wrong contract | Approved contracts only; tier rule as in close archive (shared symbols skipped). |

## Quant platform sync

P1 adds new attention stores under `cache/attention/`, inside quant Step 1's deferred `legacy_attention` view, and no perp-cache writes. P1a needs a check of Step 1 (series ids for the new stores) and of the perp domain boundary (G-11). PLAN-P1a adds a governance row if anything moves.

## Owner pins asked (approve, or change)

1. **Slicing and order.** P1a market, then P1b voices, then P1c backfill and extras, as separate PRs (P1-0).
2. **Backfill is chart-only.** Keep the Binance archive (G-30) in P1c as chart history only, and leave Telegram `?before=` backfill off. The alternative is dropping G-30 from P1 entirely.
3. **Terms decisions before switch-on (A-02).**
   - P1a: Binance futures data, Hyperliquid and DexScreener.
   - P1b: Telegram web preview, plus each feed's terms as the lists are approved.
   - Probes P-05 and P-06 run read-only before P1a's switch-on; P-02 and P-11 before P1b's.
4. **Collectors as launcher steps** with per-source owner switches (P1-1, P1-2). Night slots only if H-03 says the morning pass does not fit.

## Next

After approval: PLAN-P1a (one plan agent, sonnet), then PVL with two validators, then the owner's gate, then the Gemini envelope. P1b's PLAN starts while P1a is being built.

## Owner approval and pins (14-12-26, 23:21 UTC)

The owner approved all four pins as written: the P1a, P1b, P1c split; chart-only backfill; terms and probes before switch-on; launcher steps with owner switches, measuring H-03 right after P1a merges. The owner also asked PLAN to fold in five catches. The full text is in `narrative-zero-cost-pipeline_INNOVATE-P1-owner-review_15-12-26.md` (same folder).

1. **DEX day-1 coverage (P1-7, PLAN-P1a).** The coins already placed have no contracts in `coin_metadata.json` yet, so `dex_activity` would be not applicable for almost all of them.
   - Add a one-time bootstrap: contracts from CoinGecko platforms, with native L1 coins left out.
   - Cross-check each contract against a DexScreener pool with liquidity of at least USD 50,000 and a price that agrees with spot or CoinGecko, so spoof contracts fail.
   - The owner approves the result once, as one batch in Telegram, before the switch goes on.
2. **DEX pool hygiene and P-05 (P1-7, PLAN-P1a).**
   - Count only pools with `pair.baseToken.address == contract` (case-insensitive). Never count pools where the token is the quote, such as wrapped natives and hub tokens.
   - P-05 checks whether `/tokens/v1` returns every pool or only the main pair. If only the main pair, either document "top pool" scope or use `/token-pairs/v1/<chain>/<address>`.
   - The DexScreener docs state 300 a minute for `/tokens/v1` and `/token-pairs/v1`; 60 a minute applies to boosts, profiles and metas. PLAN sets the ledger row after P-05.
3. **Full `perp_oi` value at no extra calls (P1-5, P1-6, PLAN-P1a).**
   - Store base-asset OI next to USD OI: Binance `sumOpenInterest` beside `sumOpenInterestValue`, and Hyperliquid raw `openInterest` beside `openInterest x oraclePx`. Base-asset OI is not moved by price; P5 tests which works better.
   - Keep `globalLongShortAccountRatio` as a context fact. `/futures/data/*` counts against the 1,000-requests-per-5-minutes limit, while `premiumIndex` counts against `X-MBX-USED-WEIGHT-1m`; they are tracked separately.
   - Map scaled tickers (1000PEPE, kPEPE, 1000BONK and others) through slice B's reviewed `tradeable_markets.ALIASES`, never as a plain `f"{sym}USDT"`, and record the scale factor for base-asset OI.
4. **Telegram (P1-8, P1-9, P1-11, PLAN-P1b).**
   - Parse reactions alongside views (context only).
   - Cap pages per channel. The zero rule becomes: at least 90% of listed channels reached the day start and the canary passed, with partial coverage recorded. This is an owner change to FR-11's "every channel", and PLAN-P1b records it as a SPEC amendment.
   - Spread the channel list over independent niches, with at most 3 to 5 general news wires.
   - Remove near-identical syndicated posts across channels before counting voices.
5. **Hacker News, a full UTC day (P1-10, PLAN-P1b).** Use `tags=story`, `hitsPerPage=1000` and `numericFilters=created_at_i>=<day start>,created_at_i<<day end>`, so one or two calls cover the closed day.
