# INNOVATE-B: Narrative onboarding follow-up, slice B (zero-touch onboarding and pair activation)

**Date**: 13-12-26
**Status**: approved; the owner answered OB-1 to OB-3 on 13-12-26 (all option A)
**SPEC**: `narrative-onboarding-followup_SPEC-B_08-12-26.md` (all of OD-B1 to OD-B19 stand)
**Base**: main 91eb1ed (slice A merged as PR #289)
**Strategy (OD-B19)**: workflow, sonnet. A barrier fixed the approved-files contract first. Then four option studies ran in parallel: the probation ledger; enrichment and venue lists; the card and its buttons; and the collector, enforce parity and point-in-time record.

## Decision Summary (chosen, with rejected options)

| # | Topic | Chosen | Rejected (why) |
|---|---|---|---|
| D1 | Approved files | Two flat files in the existing overlay module: `coin_metadata.json` (`llm-approved-coin-metadata-v1`, keyed by symbol) and `pair_identity.json` (`llm-approved-pair-identity-v1`, keyed by CoinGecko id). Apply order: DEFINITIONS, DISCOVERY, HISTORY, COIN_METADATA, PAIR_IDENTITY, TRENDS, WIKI, QUERIES. One `apply_all` call, with write-then-restore by hash. | Three files (goes against OD-B4); one combined file (one bad entry breaks both readers); a temp-dir transaction (rename is not atomic across files) |
| D2 | Identity merge | Merge inside `identity.load_registry` on the default path only. Committed rows win per (coin, source, market); the overlay only adds rows. Overlay rows carrying `alt_ids` or lineage are rejected. A bad overlay falls back to the committed registry and never raises. The cache key is the committed bytes plus the overlay bytes. Add `load_registry(overlay=False)` for the probe and seed scripts. | A new wrapper with caller migration (a missed caller would never see the overlay); a merged file on disk (drift) |
| D3 | Downstream caches | New `identity.registry_stamp()`. In one commit it replaces the `identity.path()` freshness keys at `screen.py:81`, `timeline_index.py:837`, and the eight mechanical sites. | Leaving them (pages stay stale until the next bar write) |
| D4 | Class order | `coin_class.resolve` stays pure and takes `overlay_classes` between confirmed and auto. One shared helper replaces the three hand copies (`llm_onboarding_run.py:209`, `:636`, `discovery.py:417`). `Runner.site_class` reads the overlay. | I/O inside the resolver |
| D5 | Ledger | Each coin gets an optional `recent` list (≤14 entries of date and rank) and the ledger doc gets `rule_version: 2`. `recent` is not added to `ENTRY_KEYS`. A one-time migration replays the stored snapshots. The span is inclusive. A snapshot day with no snapshot is neutral; a null rank disqualifies. A per-entry guard makes the update idempotent. `inactive_since` is added for the 24-hour grace. | A shared date axis (bug-prone); a stateless ledger (the snapshot store can be rewritten); starting empty (an 11-day delay) |
| D6 | Dropped coins | The ledger still deletes the entry. A `dropped` event goes into that day's point-in-time row and the log. The pure advance runs first, then the point-in-time write, then the ledger write. | A ledger tombstone state (would break 3 readers) |
| D7 | Universe rows | Rank ≤100, plus watching and member coins up to the exit band | All ranks to 120 (costs Trends calls) |
| D8 | Enrichment probe | A thin adapter `enrichment_probe.py` calls the identity probe's `probe()` and `propose()` without changing the script, and keeps only the selected coins. It runs as its own step with its own deadline, at most 5 coins a run. Results go to one onboarding-store document, `enrichment.json`, which the bot reads only. | Moving the rules (risks changing results); reimplementing them (two sources of truth) |
| D9 | Class retries | In-call retries, honouring Retry-After, with a new `class_tries_per_day` setting (default 3) and a tries count kept in the evidence | A per-run counter ("3 days", not "3 tries a day") |
| D10 | Venue lists | New `venue_lists.py`: one ticker call per venue part (these carry volume), using slice A's `venue_client` and `http_retry`, with hosts checked against `sources.json`. It writes a venue file only when all of that venue's parts read, and nothing on failure. `tradeable_markets` gains `bybit` in its venue list, names and `MIN_SYMBOLS`. | Reusing the probe's exchangeInfo lists (they carry no volume); ccxt (calls outside the host gate) |
| D11 | DEX contracts (PL-B5) | CoinGecko's `platforms` and repository links come from the same detail call and are shown as unverified. No new host. | One DexScreener call per coin (needs a new host; slice C) |
| D12 | Card | Extend `render_proposal` and the same `coin` record. The enrichment shown is snapshotted on the record, so Approve applies what the owner saw. Every card line uses the `- ` prefix so trimming keeps the buttons. | A new record kind (duplicates eligibility); two messages (goes against AC-B7) |
| D13 | States and actions | No new top-level states. `picking.step="class"` and `decision.action` take approve_all, approve_narrative, pick and exclude. New action codes `en`, `an`, `cn`, `cx:<st|wr|cm|tf>`; `a`, `r` and `rr` are kept. The budget test is a fullmatch against `CB_RE`. Edit Narrative gets its own audit action. | New states (many coupled edits) |
| D14 | Narrative-only | A new `pair` record kind with Approve and Reject only. The backlog rule (placed but no pair identity) finds these coins again. | A flag on the applied record (`BLOCKING` treats applied as closed) |
| D15 | Shared cap | One `slots_used(day)` counts coin and pair cards plus slice A's re-proposals. Order: graduates, then backlog oldest first. A new `backlog` pass stage with its own keys goes into slice A's registry and branch guard. | A separate backlog cap (goes against OD-B16) |
| D16 | Gate report | A pure `llm_onboarding_gates.py` that `/status` calls live. The pass adds the weekly digest line. Gate lines go before the status trim. | Storing gate results in the pass record (unknown fields are dropped) |
| D17 | Collector hook | `series("bars")` skips a coin only when it is `inactive` and the 24 hours since `inactive_since` have passed. The ledger reader is stat-cached and fails open. Coins absent from the ledger keep collecting, and conversion references are untouched. | A pause file (second writer); end-dating registry rows (hides stored bars) |
| D18 | Exit digest line | Built from the day's `inactive` events, with a last-announced cursor so a skipped digest still names the coin once | |
| D19 | Point-in-time record | One parquet per data day through the cache's atomic helper, with an exists-check for first-write-wins. It includes `written_at` and `schema_version`, and the derived states member, watching, inactive, excluded and dropped. It is written after the venue lists and never pruned. | One growing table; JSON lines (the log has a cap) |
| D20 | One alert | A persisted "alerted for this file stat" marker in the bot store (today's de-dup is in memory) | |

## Contradictions found in SPEC-B (PLAN resolves; no owner input needed)

1. The refresh does not have the CoinGecko Demo key today (PL-B2), and the launchers scrub it. The key would need explicit plumbing: see OB-3.
2. `classify_max_coins_per_run` defaults to 15; AC-B12 says 5. The probe gets its own cap of 5.
3. `fetch_coin_detail` drops `platforms` and the repository links today; they will be kept.
4. `tradeable_markets` knows two venues; Bybit is added, and truncation gets a minimum for it.
5. GV-7 reads correctly only if "none on days 7-8" means no snapshot was taken. The B3 wording changes to "no snapshot" and the vector is unchanged.
6. "The store keeps exactly 14" means 14 snapshots, which can span more than 14 days.
7. The point-in-time record must be written after the venue lists, and dropped coins must be written before the ledger.
8. `excluded` and `dropped` are not ledger states. The record derives them.
9. The "N of 14 days" probation text changes to "hits of window".
10. Tests that SPEC B8 misses and that PLAN must list as rewritten, without weakening any: `test_apply_file_order_unchanged`, `test_settings_drive_the_numbers`, and the `K.coin_not_member` vocabulary plus `PASS_STAGES` from slice A's key registry.
11. `K.coin_class_unknown` (the silent skip) is replaced by the class card, as AC-B6 requires.
12. "All-or-nothing" means write then restore by hash. A power cut in the middle of an apply is covered by marking the record pending before the apply.

## Owner questions

- **OB-1. Does an exclusion apply in shadow mode?** Today the ledger and class gating only work in enforce mode, so tapping Exclude on a stablecoin would leave it on both pages until you flip the mode. Recommended: yes, your explicit exclusion applies at once in either mode.
- **OB-2. How AC-B15 parity is reached.** Under enforce, coins missing from the ledger and coins whose venue list is stale currently stay in. Recommended: keep that behaviour (fail-open, so a stale ledger never blanks both pages), prove parity by test, and reword AC-B15 to "not proven non-tradeable". The alternative makes the SPEC literal and adds a freshness guard.
- **OB-3. The Demo key in the 07:40 refresh.** Without it, the enrichment probe for 5 coins takes about 150 s at the keyless 6 s pace, against a 180 s budget with no room for retries. With it, about 40 s. Recommended: pass `PAIR_TRADING_COINGECKO_DEMO_KEY` to the refresh, with the same no-log rules; this is a deploy-config change on your PC.

## Owner answers (13-12-26, 19:32 UTC)

- OB-1: yes, an exclusion applies at once in either mode.
- OB-2: keep fail-open; parity is proven by test and AC-B15 is reworded to "not proven non-tradeable".
- OB-3: yes, pass `PAIR_TRADING_COINGECKO_DEMO_KEY` to the 07:40 refresh (never logged).

## Next

After the owner's answers: PLAN (sonnet), then PVL, then a worker envelope.
