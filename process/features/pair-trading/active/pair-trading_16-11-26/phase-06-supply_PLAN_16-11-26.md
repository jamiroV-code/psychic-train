---
name: plan:pair-trading-phase-06-supply
description: "Pair Trading - Phase 06: unlock and supply evidence (Stage 1 owner-curated unlock-schedule file with immutable daily snapshots, cited-page watcher, XRPL escrow check and CoinGecko supply snapshot; Stage 2 four size measures, kinds, revisions, five supply families, coin-drawer block)"
date: 16-11-26
metadata:
  node_type: memory
  type: plan
  feature: pair-trading
  phase: phase-06
---

# Phase 06 - Unlock and Supply Archive and Evidence

**Program:** pair-trading
**Umbrella plan:** process/features/pair-trading/active/pair-trading_16-11-26/pair-trading-umbrella_PLAN_16-11-26.md
**Date**: 16-11-26
**Complexity**: COMPLEX (one phase of a 9-phase program, delivered in two stages)
**Status**: ⏳ PLANNED
**Phase status:** ⏳ PLANNED (Stage 1 replanned 18-11-26 around the owner-curated unlock-schedule file, see "Stage 1 Replan"; Stage 1 is ready for PVL once S1-0.5 and S1-0.7 are recorded; Stage 2 adjusted where the source change touches it)
**Report destination:** process/features/pair-trading/active/pair-trading_16-11-26/phase-06-supply_REPORT_16-11-26.md (flat in the program task folder; one file with a Stage 1 section and a Stage 2 section)
**SPEC (frozen):** process/general-plans/active/pair-trading_16-11-26/pair-trading_SPEC_16-11-26.md
**Contracts:** pair-trading-contracts_REF_16-11-26.md (sections 6, 8.3, 8.6, 9, 10, 11.4, 12, 13, 14). **Ownership:** phase-blast-radius-registry.md (Phase 06 rows, Stage 1 and Stage 2)

**TL;DR:** This phase has two stages. Stage 1 starts right after Phase 01: we write each coin's unlock schedule into a reviewed file from the project's own documents, one link per event, and you approve it in batches; once a day your PC saves a dated copy of that file and never rewrites a saved day, so every later change carries the date we found it. The same daily run checks whether each cited project page changed (it keeps only a fingerprint of the page, never the page), reads Ripple's XRP escrows from the public XRP Ledger as a cross-check, and saves CoinGecko's circulating and maximum supply. Stage 1 shows nothing on the site. Stage 2 comes after Phase 02: each coin's detail drawer gains an "Unlocks and supply" block with the next unlocks under four separately named size measures (the two dollar ones through the dated quote-to-USD conversion, no peg), the unlock kinds kept apart, every schedule change with its date, and five families of other supply evidence from real approved sources. Two of those families (labelled-wallet transfers, buyback or burn) have no source yet; if research finds none, the phase is BLOCKED and comes to you, it is not passed as "unavailable". Each stage needs its own validation and your "ENTER EXECUTE MODE".

Quick links: [Purpose](#purpose) / [Entry Gate](#entry-gate) / [Checklist](#implementation-checklist) / [Acceptance Criteria](#acceptance-criteria) / [Exit Gate](#exit-gate) / [Verification Evidence](#verification-evidence) / [Handoff](#resume-and-execution-handoff)

---

## Purpose

The trader wants each upcoming unlock sized in context (US-7), an honest statement of what was and was not found about price behaviour before unlocks (US-8), and other supply evidence beyond unlocks (US-9). This phase delivers SPEC outcomes 23 to 29 and proves AC-13, AC-14, AC-15 and AC-16. It is split because of one fact from research (SPEC B3): published schedules are revised after the fact, only 49% of then-future unlocks in an archived 2024 copy exist today with the same date and amount. No free source sells or allows a daily copy of vendor schedules (Stage 1 Research Findings), so the owner chose on 2026-11-18 a schedule file curated from each project's own documents; the daily archive (C-11) snapshots it so every change is dated, and it starts as early as possible and waits for no chart work; the measures that need US-dollar prices and volumes, and the adapters that call exchange hosts, wait for Phase 02.

Where the result is shown: Stage 1 has no surface of its own beyond its source row in the section status panel (written through the Phase 01 status recorder; no file of the panel is edited). Stage 2's interim surface is one "Unlocks and supply" block in the coin detail drawer. Final placement on the Pair evidence panel and the Timeline belongs to Phase 07, which reuses this phase's components and readers. No page, no tab, no fourth view.

What this phase is not: no size threshold, no countdown to a price reaction, no colour or wording implying an expected move (SPEC outcome 28, C-19); no claim that an unlock, transfer, balance change or unstaking is a sale (C-18); no backfilled history the source does not provide; no copy of any project page or vendor schedule kept; no wallet tracking for teams, investors or market makers (SPEC research candidate).

## Overview

Context to load at RESEARCH: `process/context/all-context.md` (router), `architecture.md`, `operating-instructions.md`, `north-star.md` (invariant 5), `decisions.md` (D-2, D-16, D-32), `data-sources/all-data-sources.md` ("New dataset workflow", redistribution check), `tests/all-tests.md`; the frozen SPEC (section 5 outcomes 23-29, AC-13..16, C-11, C-15, C-17..C-19, Background B2, B3, B8); the contracts REF; the Phase 01 report (Stage 1) and the Phase 02 report (Stage 2).

Facts this plan rests on (all re-checked at each stage's Step 0):

| Fact | Where | Tag |
|---|---|---|
| Archive layout, first write wins, missed day = recorded gap, nothing committed, timestamps kept apart | REF 12.1 | PROPOSED (contract) |
| Revision kinds `moved`, `resized`, `added`, `removed`; "reconstructed from the schedule as published on" label | REF 12.2 | PROPOSED (contract) |
| Unlock payload, three kinds, four measures, two dollar formulas | REF 12.3, 8.6 | PROPOSED (contract) |
| Five supply families with proposed real-data minimums; below minimum = BLOCKED, with the owner | REF 12.4 | PROPOSED (contract) |
| `unlock_events`, `schedule_coverage()` shape, unlock event id equals the id in `/supply/unlocks` | REF 11.4 (pinned for Phase 07) | PROPOSED (contract) |
| `read_usd_bars`, `primary_series` | REF 8.3, built by Phase 02 | PROPOSED |
| The DefiLlama emissions index matched 44 of 74 eligible coins (SPEC B2). Since 2026-11-17 that source is rejected; its matched-coin count is kept only as a rough guide to how many coins publish a schedule | SPEC B2; owner 2026-11-17 | VERIFIED 15-11-26 (history only) |
| Schedules mix real vesting with recorded treasury transfers and re-locks (ARB, ZRO, ENA cases) | SPEC B3 | VERIFIED 15-11-26 |
| Disclosed exchange-wallet balances per token exist daily; staking totals from each chain's own endpoint for about 15 chains; margin borrow public on Bybit and OKX with no history | SPEC B8 | VERIFIED access 15-11-26; terms not read |
| No free API gives unlock schedules under terms that allow a daily automated copy; 37 of the 73 coins with CoinGecko ids have lead links to project documents (65 links, from an unlicensed fork of DefiLlama's removed adapter code, used only to find the project pages) | "Alternative unlock sources (17-11-26)" below | VERIFIED 17/18-11-26 |
| `cache/pair_trading/` is covered by the existing `api/data/cache/*` ignore rule | REF 2; `.gitignore:18` | VERIFIED 17-11-26 (`git check-ignore -v`); the path means `cache.CACHE_ROOT / "pair_trading"`, a repo-root `cache/` folder is NOT ignored |
| XRPL public servers: `https://xrplcluster.com/` (non-commercial, full history, listed on xrpl.org; its own page states "Free for non-commercial use", dynamic rate limiting, no key needed) and Ripple's `s1.ripple.com:51234` / `s2.ripple.com:51234` ("not for sustained or business use"). An `Escrow` ledger entry carries `Account`, `Destination`, `Amount` (XRP as a drops string, or a token object since TokenEscrow 2026-02-12), `FinishAfter` and `CancelAfter` in seconds since the Ripple Epoch | https://xrpl.org/docs/tutorials/public-servers; https://xrplcluster.com/; https://xrpl.org/docs/references/protocol/ledger-data/ledger-entry-types/escrow | Documentation read 18-11-26; `account_objects` method page and the server terms are re-read at S1-0.7 |
| Owner decisions 2026-11-18: unlock source = curated schedule file (one primary-source link per event, batch review, daily snapshot); page watcher yes (fingerprint only); on-chain checks where a schedule is provable (XRP escrow first); AC-15 "changed on the date we found it" accepted; Mobula not pursued; DefiLlama rejected | Owner, via Main | DECIDED 18-11-26 |

### Design decisions fixed by this plan (technical defaults, not owner questions; revised 18-11-26 for the curated unlock source)

1. **Unlock source and archive unit.** The unlock source is the curated schedule file (owner 2026-11-18): one reviewed JSON file per coin, `api/data/pair_trading/unlock_schedules/<coin_id>.json` (file name = CoinGecko id of the universe snapshot), committed to git like `identity.json`, schema in decision 16, read and validated by `api/data/pair_trading/unlock_schedules.py`. One archive folder per source and UTC run date under `cache/pair_trading/supply/archive/<source_id>/<YYYY-MM-DD>/` (built from `cache.CACHE_ROOT`):
   - `curated-unlock-schedules/<date>/`: `schedules/<coin_id>.json` (the exact bytes of each coin file in the PC's checkout that day), `manifest.json` (per coin: file SHA-256, `status`, `review.status`, `approved_on`, `effective` true or false, validation problems; the checkout's git commit if readable, else null), `universe.json` (eligible list with ids, market-value positions, `reason`, `as_of`, from the Phase 01 universe; no provider call).
   - `coingecko-supply/<date>/supply_inputs.json` (REF 12.1 projection).
   - `xrpl-escrow/<date>/escrows.json` (projection) and `check.json` (comparison with the curated XRP entry; decision 19).
   - `unlock-page-watch/<date>/pages.json` (metadata per cited URL) and `review_needed.json` (decision 18).
   - Every source folder has `runs/<run-time>.json`: format version, `read_at` or `fetched_at`, outcome per member, and for network sources HTTP `Last-Modified`, `ETag`, byte count and SHA-256 of each response body. No network source keeps a raw body (`retain_raw` no).
2. **Immutability.** A member file is written once, to a temporary name and then linked into place, and is never opened for writing again. A rerun on the same date may add only members that are missing (a failed fetch earlier that day) and writes a new `runs/` file; it never replaces a member. A date folder from an earlier day is never written to. A test compares hashes before and after a second run.
3. **Gaps are facts.** A date with no folder is a missed day, returned by `supply_archive.gaps()`. Nothing is copied from a neighbouring day. A failed coin or URL on a day is a per-item gap for that day; a coin whose curated entry was not effective on a day (decision 17) is a per-coin gap for revisions.
4. **What reaches disk.** The curated file is the repo's own reviewed content: its exact bytes are archived, and its schema (unknown fields forbidden) is the allow-list. Every network source keeps only an allow-list projection named in its adapter; any other field, including any vendor judgment, is dropped before anything is written. The page watcher never writes a single byte of a page body.
5. **Event identity across snapshots.** Every curated event has an `event_id`, unique within its coin, kept when the event is edited and never reused. Two effective snapshots of a coin are compared by `event_id` with exact comparison and no tolerance: a changed `date`, `date_precision` or `end` = `moved`; changed `tokens` or `tokens_per_year` = `resized`; both changed = one `moved` and one `resized` record with the same date first seen; an id only in the later copy = `added`; an id only in the earlier copy = `removed`. Curation rule: a correction of a known tranche keeps its id; a new tranche gets a new id; the owner's review checks this. Unlock ids in `/supply/unlocks` and `EventRecord.id` are `<coin_id>:<event_id>`, stable across days.
6. **Kinds are stated in the file**, chosen by the curator from the project's own wording and checked by the owner: `one-off`, `step-change`, `continuous-emission` (REF 12.3). Where the project's document does not state how a release happens, `kind` is null and `kind_text` quotes the document; the event is shown with kind text "as published" and counted in a visible "unclassified" line; it is never forced into a kind.
7. **Continuous emission** is one row per coin and recipient with `tokens_per_year`, `start`, `end` (null for open-ended issuance) and `rate_basis`, never a list of daily events. The four measures apply to that yearly amount and are labelled "per year". A dated change of a rate (a halving, a vesting stream that starts after a cliff) is a `step-change` event carrying the rate after the step.
8. **Flags.** `treasury_transfer` and `relocked` are set only in a curated event, with `flag_basis = "project-statement"` and `flag_source_url` pointing to a page the project controls (its own site, documentation, blog, governance forum post or proposal). A news article, an aggregator page or a SPEC research case is a lead, never the basis. With no basis both flags are `None`, never `False` by default. The separate annotation file planned on 17-11-26 (`unlock_annotations.json`) is dropped: the curated file is itself the project's statement, so there is no third-party archive to annotate (REF 12.3).
9. **The four measures** (all `Sourced`, never blended, never summed across coins):
   - `pct_circulating` = tokens / circulating supply, with the supply's source and date.
   - `pct_max_supply` = tokens / maximum supply, with source and date; labelled as the same thing as percent of fully diluted value.
   - `usd_value` = tokens x `close_usd` of the coin's daily bar on the stated price date (default: the last completed UTC day at computation time) from `read_usd_bars(coin_id, "1d", ...)` on `primary_series(coin_id, "1d")`; price, price date, price source and conversion source are shown.
   - `usd_vs_average_daily_volume` = `usd_value` / mean daily `volume_usd` over the 30 completed UTC days ending the day before the price date, on that same named venue. Every day must have a volume and its conversion bar; otherwise `unavailable-input` with the number of days missing. The window length is a default of this plan (the SPEC says only "a stated earlier period"); it is shown next to the figure.
   A missing input gives `unavailable-input` for that measure only; the others are still shown.
10. **Circulating and maximum supply inputs** (REF 12.1; owner 2026-11-17, unchanged by the 18-11-26 replan). CoinGecko `GET /coins/markets` by CoinGecko id list, row `coingecko-supply`, approved for `collect` and `retain`, `retain_raw` no, `display` asked at Stage 2; free Demo key read at call time from `PAIR_TRADING_COINGECKO_DEMO_KEY` (REF 14). Adapter `api/data/pair_trading/supply_inputs_coingecko.py`; projection archived as `supply_inputs.json` in its own date folder, first write wins. Rows keyed by CoinGecko id (accepting `alt_ids`), never by ticker; values in tokens; `max_supply` stated as none gives `missing`; `total_supply` kept apart and never substituted; no price, market value or volume field kept. `observed_at` is the source's own per-coin update time; a measure uses the newest archived snapshot dated on or before its computation date and is `stale` beyond the row's threshold. One batched request per daily run, stopping at the first 429; not a venue host, so no budget ledger. With the key unset, nothing is requested and that day's member is a recorded failure "Demo key not set".
11. **Timeline size.** `unlock_events` sets `size` to the event's `pct_circulating` and `size_measure = "pct_circulating"`. When that measure is not `ok` its named state is passed on; no other measure is substituted.
12. **Coverage.** `schedule_coverage()` keeps the REF 11.4 shape and states, mapped from the effective curated entry: `has-schedule` -> `has-schedule`; `continuous-emission` -> `zero-events` (no dated unlock event exists; the yearly rate is shown in the drawer); `no-schedule-published`, `not-yet-researched`, an entry awaiting review and a universe coin with no file -> `no-schedule-in-source`. `covered_from` and `covered_to` are the first and last date the latest effective schedule speaks for. Phase 06's own `/supply/coverage` adds per coin a `curation` block (`status`, `review_status`, `approved_on`, `batch`, newest `checked_at`) so the drawer can say why: "no unlock schedule published by the project (checked <date>)", "not yet researched" or "awaiting review"; coins in each group are listed by name.
13. **Supply families are sampled forward** by the same daily one-shot (extended in Stage 2), into `supply_store` as dated samples per coin, per family and, where it applies, per exchange or venue. A series before its first sample reads `not-collected-yet`; a coin outside a family's coverage list reads `not-covered`; nothing is summed across exchanges or venues. A family with no approved source has no adapter, no rows and no panel.
14. **Research note.** The dated note on pre-unlock price behaviour (SPEC outcome 28) is static text taken from SPEC Background B3 with its limits, dated, reviewed by the owner, rendered by a component in `supply/**`. It contains no threshold presented as a rule and passes the rendered-copy check.
15. **No new scheduled task in Stage 2.** The Stage 1 daily task runs the extended one-shot.
16. **Curated file schema** (format 1; `unlock_schedules.py` validates it; unknown fields are an error):

    ```json
    {"format": 1, "coin_id": "<coingecko id>", "symbol": "<as in the universe>",
     "status": "has-schedule | continuous-emission | no-schedule-published | not-yet-researched",
     "project_domains": [{"host": "<host>", "path_prefix": "/", "evidence_url": "<project page linking it>"}],
     "checked_sources": [{"url": "...", "checked_at": "YYYY-MM-DD", "reviewer": "<worker run id or owner>",
                          "outcome": "used | no-schedule-stated | unreadable-bot-check | robots-disallowed | not-found"}],
     "events": [{"event_id": "<slug>", "kind": "one-off | step-change | continuous-emission | null", "kind_text": null,
                 "date": "YYYY-MM-DD | YYYY-MM | YYYY-Qn", "date_precision": "day | month | quarter", "end": null,
                 "tokens": "<decimal string, whole tokens> | null", "tokens_derivation": "stated | computed-from-stated-share",
                 "derivation_inputs": null, "tokens_per_year": null, "rate_basis": null,
                 "recipient_label": "<verbatim from the source>",
                 "treasury_transfer": null, "relocked": null, "flag_basis": null, "flag_source_url": null,
                 "source_url": "https://...", "source_published_on": null, "checked_at": "YYYY-MM-DD", "reviewer": "<worker run id or owner>"}],
     "onchain_checks": [{"kind": "xrpl-escrow", "accounts": ["r..."], "accounts_source_url": "https://..."}],
     "review": {"status": "proposed | approved", "batch": "B01", "approved_on": null, "approved_by": null,
                "content_sha256": null, "record_ref": null}}
    ```

    Rules (each one a validator test): `coin_id` is a coin id or `alt_id` in `identity.json` and equals the file name; every `source_url`, `flag_source_url`, `accounts_source_url` and `checked_sources[].url` is `https` on a host and path prefix listed in `project_domains`, and every `project_domains` row has an `evidence_url`; `has-schedule` needs at least one `one-off` or `step-change` event or a `continuous-emission` row with an `end`; `continuous-emission` allows only open-ended rate rows and their `step-change` rate steps; `no-schedule-published` has no events and at least one `checked_sources` row with outcome `no-schedule-stated`; `not-yet-researched` has no events; `date` matches `date_precision`, and month or quarter events have an `end`; `tokens` and `tokens_per_year` are positive decimal strings (exact comparison, no float); `tokens` is null only on a `step-change` that changes a rate; `computed-from-stated-share` requires `derivation_inputs` with the share and the total both as stated in the same document (never a third-party supply figure); `kind` null requires `kind_text`; a non-null flag requires `flag_basis = "project-statement"` and `flag_source_url`; `event_id` unique in the file; `checked_at` not after the run date; `review.status = "approved"` requires `approved_on`, `approved_by = "owner"`, `record_ref` and a `content_sha256` equal to the SHA-256 of the canonical JSON (sorted keys, no whitespace) of the entry without its `review` block.
17. **Curation workflow and approval per entry.**
    - Effective entry: `review.status = "approved"` and `content_sha256` matching the current content. Anything else (a proposal, an edit after approval, a failed validation) is not effective and the coin reads "awaiting review"; nothing of it reaches a measure, a revision or a coverage state.
    - Research: one curation worker (Opus) per batch reads each coin's own documents page by page (no bulk crawl), respects robots and bot checks (a page behind a bot check is recorded `unreadable-bot-check` and not used), and writes proposed entries. The 65 lead links are used only to find the project's pages; nothing is copied from the unlicensed adapter code or its notes, and no file of it enters the repo. Aggregators and news (Tokenomist, CryptoRank, DefiLlama, CoinGecko, CoinMarketCal, articles) are never cited and nothing is copied from them.
    - Batches (73 coins with CoinGecko ids in the 2026-11-16 universe; membership re-checked against the current universe at each batch): B01-B04 the 37 lead-link coins in market-value order (B01 BTC, ETH, BNB, SOL, TRX, HYPE, DOGE, WBT, LINK, NEAR; B02 LTC, AVAX, UNI, TON, SUI, HBAR, TAO, AAVE, ENA, ONDO; B03 ASTER, ICP, PUMP, DOT, MORPHO, MNT, SKY, WLD, ARB, POL; B04 JUP, INJ, LIT, XDC, FIL, CAKE, ZRO); B05 `continuous-emission` rows for rule-based issuers outside the 37 (BCH, XMR, ZEC, ETC, KAS [INFERENCE: confirmed or corrected from each protocol's own documents]; BTC, LTC and DOGE get theirs inside B01-B02); B06-B08 the remaining 31 (B06 XRP, LEO, ADA, RAIN, XLM, CC, QNT, SHIB, CRO, M; B07 OKB, PEPE, WLFI, HTX, JST, BGB, VVV, KCS, GT, RENDER; B08 NIGHT, ALGO, ATOM, PI, NEXO, PEARL, BTW, PIEVERSE, BDX, EURC, STX). A coin entering the universe later joins the next batch; a universe coin with no file reads `not-yet-researched`.
    - Review: `api/scripts/pair_trading_unlock_review.py show --batch <id>` prints, without any network call, a table per coin (status, every event with date, precision, tokens, verbatim label, kind, flags, source link, `checked_at`), the validation result and the hosts the page watcher would add. The owner answers per coin: approve, or change with a reason. After the owner's written answer, quoted in the phase report, the worker runs `approve --batch <id> --coins <ids> --record-ref <report section> --on <date>`, which writes each approved entry's `review` block and hash; the same commit adds that batch's approved hosts to the `unlock-page-watch` row. Main commits; the owner's PC runs whatever its checkout contains.
    - Dates: a change is "found on" the first archive date whose snapshot holds it as effective (`first_seen_on`); the event's `checked_at` (the day the curator read the changed document) is kept next to it. Days before a coin's first effective snapshot are history the archive does not have for that coin; the drawer labels earlier events "reconstructed from the schedule as published on <first effective archive date>" (SPEC outcome 27 wording; owner 2026-11-18 accepted that dates are the dates the change was found).
18. **Page watcher** (`api/data/pair_trading/unlock_page_watch.py`, source `unlock-page-watch`).
    - Scope: every distinct cited URL of effective entries (`source_url`, `flag_source_url`, `accounts_source_url`, `checked_sources[].url`). A URL whose host is not in the row's approved `hosts`, or whose entry is not effective, is `host-not-approved` and gets no request.
    - Robots (RFC 9309): `robots.txt` read once per host per run; 2xx parsed; 4xx = no restriction; 5xx, timeout or unreachable = everything disallowed for that run. Product token `justowling-unlock-watch`, a fixed honest User-Agent string; no browser imitation. A disallowed URL is `robots-disallowed` and gets no request.
    - Request: `HEAD`; if `HEAD` is refused (405, 501) or returns neither `ETag` nor `Last-Modified`, one `GET` whose body is streamed into SHA-256 and discarded (never written, never logged), capped at 10 MB (`too-large` beyond); timeout 20 s; redirects followed only inside approved hosts (`redirected-off-host` otherwise, not followed).
    - Refusals: 401, 403, 429, 503 or a challenge marker (`cf-mitigated: challenge`) = `refused` with the status; no retry that run, no header change, no browser, no other route (D-16); the host's remaining URLs that run are `skipped-host-refused`.
    - Pacing: one host at a time, one request at a time per host, at least 10 s apart (longer if the host's `Crawl-delay` says so), at most 30 URLs per host per run (the rest `deferred`, oldest-checked first next day); the watcher stops after 30 minutes in total (`deferred` for the rest).
    - Kept per URL: url, host, outcome, HTTP status, `ETag`, `Last-Modified`, body SHA-256 (GET only), byte count, `fetched_at`. Nothing else.
    - Change: compared with the URL's newest earlier record; a changed status class, `ETag`, `Last-Modified` or hash puts the URL into `review_needed.json` with the earlier and later metadata and the coins and events citing it. A URL whose hash changed on each of its first three checks with no `ETag`/`Last-Modified` change is listed once as `content-varies-each-fetch` and is compared by `ETag`/`Last-Modified` only from then on (`not-watchable` if it has neither).
    - Surfacing: `sources.record_status("unlock-page-watch", ok=True, reason="<n> cited pages changed: review needed")`, a log line, and `pair_trading_archive_supply.py --review` (archive read only, no network) printing every open item. An item closes when a later batch re-checks the page and either changes the entry or records "checked, schedule unchanged" in that coin's `checked_sources`. The watcher never edits the curated file. Not shown on the site.
19. **XRPL escrow check** (`api/data/pair_trading/onchain_xrpl_escrow.py`, source `xrpl-escrow`; evidence, not a replacement).
    - Endpoint: one documented public server approved by the owner at S1-0.7 (candidate `https://xrplcluster.com/`, non-commercial use free; alternative Ripple `s2.ripple.com:51234`, which Ripple says is not for sustained use).
    - Calls: JSON-RPC `account_objects` with `type: "escrow"` and `ledger_index: "validated"`, paged by `marker`, one account at a time, at most 20 requests per run, stop at the first error or 429. Accounts come only from the XRP entry's `onchain_checks[].accounts`, each from a Ripple-controlled page (`accounts_source_url`); never guessed.
    - Projection: per escrow `index`, `Account`, `Destination`, `Amount` (XRP drops string -> XRP decimal string; a token amount object is recorded `not-xrp` and ignored), `FinishAfter` and `CancelAfter` (Ripple Epoch seconds + 946684800 -> ISO UTC), and the validated `ledger_index` and `ledger_hash`.
    - Comparison (`check.json`), exact: per curated XRP event with a day date, `matches` (an escrow with `FinishAfter` on that UTC date and the same XRP amount), `differs` (same date, other amount), `no-onchain-counterpart`; per escrow with no curated event, `onchain-only`. `differs` and `onchain-only` join the review list. Revisions come only from the curated archive; the check is not shown on the site in Stage 1.
    - XRP is not among the 37 lead coins; its entry comes in B06 unless the owner moves it earlier. Until it is effective and the endpoint approved, the reader is built and tested on hand-made fixtures and the live check reads `not-effective-yet`.
20. **Exit codes of the one-shot** (precedent `snapshot_liqtide.py`, D7): `0` every source done or classified; `1` nothing written (curated folder unreadable and no other member written); `2` written with at least one flagged item (invalid entry, failed supply snapshot, refused or failed URL, failed XRPL read); `3` a required source (`curated-unlock-schedules`, `coingecko-supply`) not approved, nothing requested from it. An optional source (`xrpl-escrow`, `unlock-page-watch`) still `pending` is skipped and recorded without changing the exit code. Pages that changed are not an error: they go to the review list and the status reason.

### B-4 and B-5: research-unresolved families

"Large transfers to or from labelled wallets" (B-4) and "buyback or burn amounts with method text" (B-5) have no identified free structured source. That is not proof none exists. Handling, fixed here:

1. Stage 2 Step 0 continues the search, read-only (documentation and terms pages only). Directions to examine, none validated, all [INFERENCE]: for B-4, the exchange-disclosed wallet address lists behind the exchange-balance source combined with a chain's own public transfer data, so that the label is "wallet disclosed by exchange X" and nothing more; for B-5, a project's own published burn or buyback record with its method text, or a chain's own public figure for a burn address. A free key is not a paid tier, but it still needs the owner's approval; a source behind a bot check or a paid tier is out (C-1, D-16).
2. For each family the research ends in exactly one of two recorded outcomes: (a) a source is validated (documented endpoint, terms read, real shape pinned after approval) and the owner approves it, then the adapter is built and the family must reach its minimum (1 approved source, 1 universe coin; method text verbatim for B-5); or (b) no source could be validated.
3. Outcome (b) makes the family **BLOCKED**, and with it Phase 06, because AC-16 names all five families. It is not passed, not shown as an "unavailable" panel, and not moved to a backlog. The owner decision "below-minimum supply family" (umbrella) is asked with these options stated: keep the phase BLOCKED while the search continues; approve a specific source the research found but could not use without that approval; or change the SPEC criterion for that family, which is the owner's act on the frozen SPEC and sends this plan back through validation. The plan recommends none of them in advance, since the choice depends on what the search finds.
4. The other three families and all unlock work proceed to CODE DONE and TESTING meanwhile; Phase 07 waits for Phase 06 VERIFIED, and that consequence is stated to the owner with the question.

### Execution strategy (vc-agent-strategy-compare, Simple Mode, recorded 16-11-26)

| Signal | Present | Evidence |
|---|---|---|
| S1 multi-package (3+) | No | `api/`, `web/`, three small files under `deploy/pair-trading/` |
| S2 schema/API surface | Yes | four `/supply/*` routes, two new stores, an archive format that cannot be changed later without losing comparability |
| S3 3+ viable directions | Yes | five supply families with different sources, two of them with an open source search |
| S4 phase program | Yes | 9 phases |
| S5 depth requested | No | |
| S6 high-risk class | Yes | public API, external-source trust boundary, irreversible data (an immutable archive), a new scheduled task |
| S7 5+ files | Yes | Stage 1 about 25 files (curated-file module and review script, archive store, three adapters, one-shot, launcher, tests and fixtures); Stage 2 about 50 |

Score 5/7 (HIGH).

| Strategy | Agent count | Verdict |
|---|---|---|
| Sequential | Stage 1: 7; Stage 2: 7 (one per loop step, each stage) = 14 | **Chosen for both stages.** Stage 1 is small and its format must be right the first time. Stage 2's measures, kinds, revisions, readers and drawer block are one chain over one model file, and every family adapter writes to the same store. |
| Parallel subagents | Stage 2 RESEARCH only: 1 + 3 (staking chains; exchange balances and borrow; B-4 and B-5 search) + 1 merge = 5 | Acceptable only for the read-only source research at Stage 2 Step 0, and only if the owner allows subagents; findings do not depend on each other. Rejected for EXECUTE: shared store, shared models, per-source approvals arriving one at a time. |
| Workflow | P7 x A1 x I2 = 14 | Rejected: no workflow runner in this harness. |
| Agent team | M3 x R1 = 3 | Right by score, unavailable in this harness; supervision gates replace live cross-talk. |

Recommended: sequential, one agent per loop step in each stage, opus only for EXECUTE, sonnet elsewhere; EVL by an independent tester in each stage. Cost guard not triggered. The owner confirms this before each EXECUTE.

---

## Stage 1 Research Findings (RESEARCH, INNOVATE, PLAN-SUPPLEMENT; 17-11-26)

Worker P06Research, model Opus, worktree `C:/Users/jamir/Documents/my_site-pair-trading` at `3e3ca46b`. Read only: no source code changed, no data endpoint called. One metadata request was made (HEAD of the emissions index, below). Context loaded: vc-context-discovery for `pair-trading`, REF 6, 12.1, 14 and 15, the Phase 01 report, `sources.py`, `sources.json`, `universe.py`, `api/data/cache.py` (write helpers), `api/scripts/snapshot_liqtide.py`, `deploy/start-collector.ps1`, `deploy/register-tasks.ps1` (triggers only), SPEC B2, B3, B10, `process/context/data-sources/all-data-sources.md` ("New dataset workflow").

Superseded in part on 18-11-26: the DefiLlama emissions source is rejected (S1-0.2, the emissions part of S1-0.4 and the index rows of the Decision Summary are history only), and the owner chose the curated schedule file (see "Stage 1 Replan" at the end of this section). D1-D10 and S1-0.3 still hold; step numbers inside this section (S1-A1, S1-A4, S1-D2) are the 17-11-26 numbering: their rules now apply to every network adapter (S1-C, S1-D, S1-E) and to the sources.json step S1-H2.

### S1-0.1 Drift against the built Phase 01 code

| # | Where | Plan or REF says | Built code says | Effect |
|---|---|---|---|---|
| D1 | `sources.py` | "`sources.permits(...)` before a client exists" | `permits(source_id, action, rows=None)` plus `gated_client(source_id, action, factory)` ("the only way an adapter gets a client") | S1-A1 and S1-A4 get their client through `gated_client`; the no-client test asserts the factory was never called. |
| D2 | `sources.py` | `sources.record_status` | `record_status(source_id, *, ok, at, reason="")`, written to `CACHE_ROOT/pair_trading/_status/<id>.json` | The one-shot calls it once per source per run with `at` = run time; no drift in meaning. |
| D3 | `api/data/cache.py` | "temporary name then move" (design decision 2) | `_atomic_write_bytes` / `_atomic_write_json` end in `os.replace`, which overwrites an existing file | They cannot give first-write-wins. `supply_archive.write_member` writes the temporary file, then `os.link(tmp, final)` (fails with `FileExistsError` on NTFS and POSIX, atomic) and removes the temporary file; a raised `FileExistsError` is the refusal. `cache.py` is not edited. |
| D4 | `universe.py` | "eligible list with ids and market-value positions" | `load(today) -> PairUniverse(reason, as_of, coins[UniverseRow(symbol, coin_id or None, name, market_cap_rank)], ...)` | A coin with `coin_id = None` (reference override) is recorded per coin as `no-coin-id`, a fourth outcome next to `absent-from-index`; `universe.json` records `reason` and `as_of`. `alt_ids` are not in `universe.py`; they are read from `identity.json` through the Phase 01 identity reader. |
| D5 | `sources.json` | REF 6 example row | `defillama-emissions` row present, `pending`, `docs_url` null, `stale_after_seconds` 172800; `coingecko-supply` row already present, `pending`, `stale_after_seconds` null; an extra internal row `attention-narratives` (Phase 01 deviation 1) | Proposed values for both rows are listed below; written only at S1-D2 after approval. |
| D6 | Path wording | `cache/pair_trading/supply/archive/...` | Real path `api/data/cache/pair_trading/...` (or `SCREENER_CACHE_ROOT`); `git check-ignore -v` matched `.gitignore:18:api/data/cache/*` | Code always builds the path from `cache.CACHE_ROOT`; the Exit Gate command already uses the real path. |
| D7 | `snapshot_liqtide.py` exit codes | "per the existing one-shot precedent" | `0` clean, `1` fetch or write failed (nothing usable), `2` archived but flagged | One-shot: `0` every eligible coin archived or classified; `1` index fetch failed or nothing written; `2` written with at least one `fetch-failed` coin or a failed supply snapshot; `3` source not approved (nothing requested). |
| D8 | Launcher pattern | `deploy/start-collector.ps1` | Dot-sources `_common.ps1`, `Import-MySiteConfig -LogName`, sets `SCREENER_CACHE_ROOT` from `CacheRoot`, `-DryRun` prints and exits 0, runs `uv run --project api python ...` in `RepoRoot`, logs the exit code with its meanings | `start-pair-archive.ps1` copies this shape (log name `pair-archive`, `-DryRun`, passes `--dry-run` only when asked). |
| D9 | Scheduled task | "daily task" | `deploy/register-tasks.ps1` registers only `-AtLogOn` triggers | A daily trigger is a new pattern: `New-ScheduledTaskTrigger -Daily -At <time>` with `StartWhenAvailable` so a missed start runs at next boot; `register-archive-task.ps1` is separate and `register-tasks.ps1` is not edited. |
| D10 | Phase 01 | Entry gate: Phase 01 VERIFIED | Report status 🧪 TESTING at `3e3ca46b`; owner confirmed on the PC 17-11-26 | Closed by the Phase 01 close in this batch (not this plan's file). |

### S1-0.2 Emissions source (`defillama-emissions`)

| Question | Finding | Evidence |
|---|---|---|
| Documented address | The documented unlock endpoints are `GET /api/emissions` and `GET /api/emission/{protocol}` on `https://pro-api.llama.fi/{KEY}`, marked Pro, "requires a paid API key ($300/mo)" and "NOT available on the free API". `defillama-datasets.llama.fi/emissionsIndex` and its per-slug files appear in no DefiLlama documentation found. | https://api-docs.defillama.com/llms.txt (Pro-only list: "Token Unlocks: /api/emissions, /api/emission/{protocol}"); https://api-docs.defillama.com/llms-pro.txt ("Token Unlocks"); https://raw.githubusercontent.com/DefiLlama/api-docs/main/llms-pro.txt |
| Terms: collect | Clause 8.9: users agree not to "programmatically access any API other than our official public API"; 8.12: not to "use robots, spiders or other automated means to access the Site for any purpose". The datasets host is not part of the official public API, so a daily automated fetch conflicts with 8.9 as written. | https://defillama.com/terms (effective 24 June 2025, read 17-11-26) |
| Terms: keep, keep raw | Clause 7: licence "to access and use the Site for personal, non-commercial purposes"; 8.1: not to "modify or copy the materials"; 8.4: not to "mirror" the materials. Nothing grants keeping a copy; a daily archive is a copy. | same |
| Terms: show privately | Personal, non-commercial viewing is licensed (clause 7); showing on the owner's private site is the closest fit, but it rests on data collected in conflict with 8.9. | same |
| Terms: redistribute | 8.6 no reselling, 8.7 "republish the data in any form without permission": no. | same |
| Enforcement | Clause 14: termination, injunction, and liquidated damages "up to USD 100,000 per violation". | same |
| Update cadence | `Last-Modified: Tue, 17 Nov 2026 16:04:27 GMT` at 16:21 UTC: the file changes during the day. DefiLlama's methodology describes unlock schedules as "built from vesting contracts and documented allocations"; its FDV page says maximum-supply data is "imported directly from coingecko". No published refresh time. | HEAD below; https://docs.llama.fi/llms-full.txt ("Unlocks / Emissions", "Fully Diluted Valuation") |
| Rate limit | None published for the datasets host; the free API says only "Standard". | https://api-docs.defillama.com/llms.txt |
| Metadata request (the one allowed) | `curl -sI https://defillama-datasets.llama.fi/emissionsIndex` -> `200`, `Content-Type: application/json`, `Content-Length: 23632049`, `ETag: "663471282d2a8740315e49bc4d948855"`, `Last-Modified: Tue, 17 Nov 2026 16:04:27 GMT`, `Server: cloudflare`, `cf-cache-status: DYNAMIC`. No body read, nothing written. | 17-11-26 16:21:48 UTC |
| Row proposal (only if approved) | `docs_url`: none exists for this host (put the terms URL and the approval record instead); `hosts`: `["defillama-datasets.llama.fi"]`; `key_required`: false; `stale_after_seconds`: 172800 (unchanged). | - |

Conclusion: the source cannot be validated as a documented endpoint with terms that allow collecting and keeping it. REF 6 rule 3 allows an undocumented endpoint only with the owner's explicit approval "as such", and SPEC C-1 / D-16 rule out the paid Pro tier. This plan's blocker "the emissions source not approved, or its terms do not allow keeping the data" therefore applies now, and goes to the owner at once (each day without the archive is lost history). The SPEC's own research fetched this host once (SPEC B1 sources); that does not settle permission (SPEC B10).

Options for the owner (the worker recommends 1, and 3 only after 1 is refused or unanswered for a period the owner sets):

1. **Ask DefiLlama for written permission** (clause 8.9 and 8.7 both say "without permission"): one daily automated fetch of `emissionsIndex` and the per-slug files for the eligible coins (about 75 files), kept privately for personal, non-commercial use, never republished. Contact: the e-mail on https://defillama.com/terms ("Questions or requests regarding these Terms"). With a "yes" in writing, approve `collect`, `retain`, and `retain_raw` per the answer below; the archive starts the next day.
2. **Pay for the Pro API** ($300 a month): documented endpoints, but it breaks the SPEC's free-sources rule (C-1, D-16); that is an owner change to the frozen SPEC.
3. **Approve the undocumented host explicitly as such**, accepting the terms conflict and its stated penalties. Not recommended.
4. **Keep Stage 1 BLOCKED** and accept that schedule history is not archived until one of the above. AC-15 (revisions) then has no data, and the Phase 06 VERIFIED path is blocked.

`retain_raw` (only relevant once collecting is allowed): recommend **no**. The index alone is about 23.6 MB a day (about 8.6 GB a year) before per-coin files; the SHA-256, byte count, `ETag` and `Last-Modified` already prove what was fetched, and an allow-listed projection is the only copy the analytics need. Say yes only if the permission granted under option 1 explicitly covers keeping the files as published.

### S1-0.2a Supply inputs: candidate A or B

| | A: figures inside the emissions files | B: CoinGecko `/coins/markets` by id list (`coingecko-supply`) |
|---|---|---|
| Documented | Only for the paid Pro endpoint (`circSupply`, `circSupply30d`, `maxSupply`, `gecko_id`); no unit or per-coin time field documented | Yes, keyless and Demo: `GET https://api.coingecko.com/api/v3/coins/markets?vs_currency=usd&ids=<comma list>`; "Maximum of 250 IDs per request"; `per_page` 1..250 (https://docs.coingecko.com/demo/reference/coins-markets) |
| Fields | `circSupply`, `maxSupply` [INFERENCE: same in the dataset file]; units not stated | `circulating_supply`, `total_supply`, `max_supply` (tokens; `max_supply` can be null), `last_updated` (ISO-8601 per coin) = `observed_at` |
| Calls | none extra | one request per day for the 74 eligible ids (one page) |
| Key | n/a | none needed; keyless pool "~5 calls/min (dynamic)", shared per IP (https://docs.coingecko.com/docs/keyless-public-api); a free Demo key gives 100 calls/min (https://docs.coingecko.com/docs/errors-and-rate-limits). No CoinGecko key is used anywhere in `api/` or `deploy/` today (only a redaction test mentions `x_cg_demo_api_key`). |
| Terms | Same blocker as the schedules (above); and DefiLlama says its maximum-supply data comes from CoinGecko, so A is CoinGecko data second-hand | API Terms (https://www.coingecko.com/en/api_terms) clause 6: "We do not encourage caching or storage of Data. However, if you must cache or store Data: You should refresh the cache at least every 24 hours", apply security measures, and delete all stored Data if access is terminated; storing is otherwise not allowed "except as expressly permitted". Attribution: "Powered by CoinGecko", legible, at least size 10, where the data is displayed. The keyless page says it is "not suitable for production workloads, scheduled polling" and is governed by the API Terms. |
| Redistribute | no | no (repo constant `COINGECKO_REDISTRIBUTABLE = False` in `api/analytics/narrative/history.py`) |
| Other callers of `api.coingecko.com` in this repo | - | `api/data/attention/coingecko_attention.py` (`/coins/markets`, `/coins/{id}/market_chart`, `/coins/{id}`), `api/data/coingecko_adapter.py` (`/search/trending`, nightly narrative snapshot), `api/data/symbol_index.py` (`/coins/list`, at most daily), `api/scripts/pair_trading_identity_probe.py` (`/coins/{id}`, owner-run). This phase adds one request a day. |

Recommendation: **B**. Reasons: it is documented and free; it gives the exact REF 12.1 fields with a per-coin update time; it is independent of the emissions blocker; A has no documented unit or time field and is the same CoinGecko data second-hand under DefiLlama's stricter terms. Conditions: a daily snapshot is a refresh within 24 hours, which clause 6 asks for; keeping dated snapshots is storage "if you must", for the stated reason that `pct_circulating` must use the supply as of its date; `retain_raw` **no** (the response carries price and market-value fields the allow-list drops, and storing them serves nothing); display (Stage 2) only with "Powered by CoinGecko" next to the figures; delete everything if CoinGecko ends access. Keyless use for one scheduled call a day is against the keyless page's advice; the owner may prefer a free Demo key (one secret, owner-held, outside the repo; an env name would need a REF 14 entry). Recommended: keyless first, stop at the first 429, and move to a Demo key only if 429s are recorded.

Row proposal for `coingecko-supply`: `docs_url` `https://docs.coingecko.com/reference/coins-markets`; `hosts` `["api.coingecko.com"]`; `key_required` false; `stale_after_seconds` 172800 (one missed day tolerated).

### S1-0.3 Ignore rule and patterns

- `git check-ignore -v api/data/cache/pair_trading/supply/archive/defillama-emissions/probe` -> `.gitignore:18:api/data/cache/*` (ignored). No `.gitignore` edit needed.
- Exit codes and launcher: D7, D8, D9 above.

### S1-0.4 Shape-pin method (decided)

1. Only after approval. The owner runs `start-pair-archive.ps1 -DryRun` then `pair_trading_archive_supply.py --dry-run` on the PC.
2. `--dry-run` fetches the index and one schedule file per distinct shape (and, with B, one `/coins/markets` page), writes nothing, and prints a key tree only: every JSON path with its type and how many entries carry it, never a value. With 23.6 MB of index this is the only readable form.
3. The worker writes the allow-list from that tree and a hand-made fixture with the real field names and invented values marked `"TEST-VALUE"` or obviously round numbers; no third-party value is committed.
4. The opt-in `-m integration` test compares the live key tree with the allow-list and reports added or removed paths; it never asserts values.

### Decision Summary (INNOVATE)

| Decision | Choice | Rejected | Why |
|---|---|---|---|
| Archive layout | As design decision 1, per `source_id` and UTC fetch date; `universe.json` adds `reason`, `as_of`; per-coin outcomes add `no-coin-id` | One file per day | Per-member first-write-wins and same-day refill need separate files. |
| Index projection (void 18-11-26: source rejected) | Keep the id-to-slug map for every index entry (small) plus the allow-listed fields of the eligible coins' entries; drop the rest | Keep the whole index projected | 23.6 MB a day; only eligible coins are used; the full id map still shows when a new coin appears. |
| First-write-wins | Temporary file, then `os.link` to the final name; `FileExistsError` = refused | `os.replace` (cache helpers), check-then-rename | `os.replace` overwrites; check-then-rename races. |
| Supply inputs | Candidate B, one request a day with the owner's free Demo key (owner 2026-11-17), stop at first 429 | A | See S1-0.2a. |
| Shape pin | Key-tree dry run, hand-made fixtures | Committing a recorded response | Terms (no copy or republish); size. |
| Schedule time | Daily, owner's choice of time, `StartWhenAvailable` | At logon | The archive date is the UTC fetch date; one run a day is the contract. |

### Inner Loop Refresh Note (PLAN-SUPPLEMENT, 17-11-26)

Sections changed: Phase status line; Overview facts table (field names, ignore rule, index size, terms); this findings section; Step S1-0 boxes; Stage 1 loop steps 1-3; Resume handoff. Checklist steps S1-A to S1-D are unchanged in scope; their method details are fixed by D1-D9 and the Decision Summary (PVL to fold them into the Validate Contract). Open: S1-0.5 (test baseline at the PVL base) and the owner's answers below. No REF or registry edit here; REF issues are returned to Main.

### Owner approval request (17-11-26; ANSWERED 17-11-26: 1 DefiLlama rejected, 2 CoinGecko with a free Demo key, 3 12:00 local with catch-up)

> **Phase 06 Stage 1: three answers needed.**
>
> 1. **Unlock schedules (DefiLlama).** DefiLlama documents unlock data only in its paid API ($300 a month). The free file we planned to read daily is not documented, and DefiLlama's terms (defillama.com/terms, clause 8.9) forbid automated access to anything but its official public API, and copying or republishing without permission. I cannot ask you to approve it as it stands. Choose one:
>    a. I draft a short e-mail asking DefiLlama for written permission to fetch the file once a day and keep it privately (recommended);
>    b. pay for the Pro API (changes the free-only rule in the SPEC);
>    c. approve the undocumented file anyway, accepting the terms risk (not recommended);
>    d. leave the archive blocked for now.
>    If permission comes: approve `collect` and `retain`; keep raw files: **no** recommended (about 24 MB a day; the stored hashes prove what was fetched).
> 2. **Circulating and maximum supply.** Recommended: CoinGecko's documented coin-market list, one request a day for the 74 coins, no key, only the three supply figures and CoinGecko's update time kept, never shared, shown later with "Powered by CoinGecko". Approve `collect` and `retain` for `coingecko-supply`? Keep raw responses: **no** recommended. (Alternative: the figures inside the DefiLlama file, which share question 1's problem.)
> 3. **Daily run time.** At what local time should the Windows task run each day? Suggested: 12:00, with "run as soon as possible after a missed start" so a PC that was off still archives that day when it starts.

### Alternative unlock sources (17-11-26)

Worker UnlockAlt, model Opus, worktree at `259275ac`. Research only: no source code, no archive, no REF or registry edit. Asked because the owner rejected the DefiLlama datasets file (clause 8.9) and the $300/month Pro API. Universe: 73 coins with CoinGecko ids in `api/data/pair_trading/identity.json` (the 74th eligible coin has no CoinGecko id and is not counted below). Requests made: documentation and terms pages; GitHub API metadata for the adapter repository and its forks plus one tarball of the newest fork (code reading, held in a temp folder); **one** sample request to Mobula's documented demo server; **one** sample query to Sablier's documented public indexer. One page refused with a Cloudflare bot check (`coinmarketcal.com/developer/pricing`); it was not retried and the same plan table was read from `coinmarketcal.com/developer`. No third-party data value is kept in the repo.

#### Ranked result

| Rank | Source | Cost / key | Automated fetch, keep, show privately | Coverage of the 73 (method) | Fields | As-published history | Verdict |
|---|---|---|---|---|---|---|---|
| 1 | **Owner-curated primary-source file** (project tokenomics docs, foundation posts, protocol rules), revision-tracked | Free, no key | Yes by construction: facts taken from the project's own public documents, with a link per event; no vendor terms involved. A daily automated fetch of the cited pages is a separate, optional step that needs a per-site robots/terms check | Every coin gets a status (dated schedule, rule-based emission, or "no schedule published"). Dated schedules expected for about 40-50 coins [INFERENCE]; 37 coins already have a list of 65 primary-source links (from the adapter files, rank 4) | Date, tokens, recipient label as the project words it, kind (cliff / step / continuous) stated directly | Revision = a dated change to the file (git history plus the daily archive snapshot of the file); the date is when the change was found, not when the project changed its page | **Recommended** |
| 2 | Mobula API (`/api/1/metadata`, `multi-metadata`, field `release_schedule`) | Docs: free plan, 10,000 credits/month, 1 request/s; free key at admin.mobula.io | Terms allow "personal or commercial purposes"; no caching or storage ban; attribution not required | Unknown: the one sample returned `403 {"message":"API access is unavailable on the Free plan"}` from the documented keyless demo server | `unlock_date`, `tokens_to_unlock`, `allocation_details` (label -> tokens); **no** cliff/linear field | Only what the endpoint returns that day; a daily archive would build the history | Conditional: only if a free key actually works (owner check) |
| 3 | On-chain readers (Sablier indexer, project vesting contracts, XRPL escrow) | Free; public indexer or free RPC | Sablier indexer and RPC endpoints are published for public use; per-provider RPC terms still to read | Sample: 16 ERC-20s of the universe on the Sablier indexer -> streams for ARB, LINK, PEPE, SHIB, UNI, WLD, ZRO, but only **5 live** (ARB grant streams); none is a team or investor schedule | Exact on-chain amounts, start, end, cliff, shape, recipient address (no label) | Contract state is the truth at that block; no "published schedule" | Complement for a handful of coins only |
| 4 | DefiLlama emissions adapters (code) | Free | **Repository gone**: `github.com/DefiLlama/emissions-adapters` returns 404 (HTML and API, 17-11-26); forks are detached and carry **no licence** | 37 of 73 by file name and `coingecko:` id in the newest fork (2026-04-01) | Hand-coded `manualCliff` / `manualLinear` / `manualStep` per section label, plus `meta.sources` links | Frozen at the fork date; no daily change to observe | Not a source; use only as a lead list of primary-source links for rank 1 |
| 5 | Tokenomist (token.unlocks.app) | Free plan has **no API**; free trial by form (50 tokens, upcoming 7 days); Pro $69/month = 1,000 calls; Standard $249.95 | API terms 5.2 personal/non-commercial; 7.3(c) no automated gathering and no "download or store any Service without our prior written consent" | Not counted (token list needs a key) | Unlock events with cliff vs linear, allocations | Sells exactly the history we need ("Point-in-time", Standard and up) | Out: paid, and storage needs written consent |
| 6 | DropsTab API (`/tokenUnlocks/{coinSlug}`) | Basic $19, Advanced $59, Pro $299/month; "Builders Program" free for at most 3 months (students, hackathons) | Not read further (no lasting free tier) | Not counted | Allocation names, unlock dates, amounts | Daily archive only | Out: no free tier |
| 7 | CryptoRank API (`/v3/currencies/{id}/vesting/*`) | Unlock and vesting endpoints only on Pro, $475/month; free Sandbox excludes them | Sandbox licence CC BY-NC-SA | Not counted | TGE share, phases, frequency, allocations | Daily archive only | Out: paid |
| 8 | Messari Token Unlocks API | Enterprise only ("For access to ... Token Unlocks ... get in touch") | - | - | Events, vesting schedule | - | Out: enterprise |
| 9 | CoinMarketCal API | Free key: next 7 days, top 100 coins, 3,000 calls/month, 24 h delayed, "Internal only" | Internal use only | Titles and dates only; categories (so "unlock" filtering) are Standard+ ($99-149/month) | **No token amount field at any tier**; no recipient | Has `/v2/events/cancellations` (removals) | Out: no amounts |
| 10 | CoinMarketCap API (free Basic key / keyless) | Free | - | - | **No unlock or vesting endpoint** among the 111 paths of its OpenAPI file | - | Out: no such data |

CoinGecko's documentation index (294 lines) has no unlock, vesting or emission endpoint either.

#### Evidence per candidate

1. **DefiLlama emissions adapters.** `curl -sI https://github.com/DefiLlama/emissions-adapters` -> 404; `api.github.com/repos/DefiLlama/emissions-adapters` -> 404; the DefiLlama organisation's repository list has no emissions repository. Surviving copies report `fork: false, parent: null` (Omni-Chain-Protocols/emissions-adapters, pushed 2026-04-01; Define101, 2024-05-23; 0xnirmal, 2023-03-17), and `credbull/DefiLlama-emissions-adapters` now names `0xnirmal` as its network root: the original left public view [INFERENCE: made private or deleted]. No copy has a LICENSE file (`license: null`), so no right to copy or run the code is granted. In the newest copy: 310 protocol files; most schedules are hand-written constants (example `protocols/zro.ts`: four sections, `meta.sources` = one LayerZero Foundation post, `meta.notes` stating an assumed 2-year linear unlock). At runtime the manual files call nothing; others call Dune (`DUNE_API_KEYS`), DefiLlama's internal ClickHouse (`CLICKHOUSE_HOST/USERNAME/PASSWORD`), `pro-api.llama.fi/${INTERNAL_API_KEY}`, `coins.llama.fi/prices/historical/...?apikey=`, `api.llama.fi/_fe/static/configs` and `api.llama.fi/emission/<slug>` (`runner/utils.ts`, `utils/dune.ts`, `utils/clickhouse.ts`, `utils/convertToChartData.ts`). Running the manual files locally would not touch a DefiLlama API, so clause 8.9 would not be engaged, but the code licence problem and the frozen state remain, and the files are DefiLlama's own interpretation (assumptions in `notes`). Matched coins (37): BTC, ETH, BNB (`bsc`), SOL, TRX, HYPE, DOGE, WBT, LINK, NEAR, LTC, AVAX, UNI, TON (`the-open-network`), SUI, HBAR, TAO, AAVE, ENA, ONDO, ASTER, ICP, PUMP, DOT, MORPHO, MNT, SKY, WLD, ARB, POL, JUP, INJ, LIT, XDC, FIL, CAKE, ZRO. Not matched (36): XRP, ZEC, XMR, LEO, ADA, RAIN, XLM, BCH, CC, QNT, SHIB, CRO, M, OKB, PEPE, WLFI, HTX, JST, BGB, VVV, ETC, KCS, GT, RENDER, KAS, NIGHT, ALGO, ATOM, PI, NEXO, PEARL, BTW, PIEVERSE, BDX, EURC, STX. (SPEC B2's 44 matches came from the live index, which is larger than this April copy.)
2. **Tokenomist.** https://docs.tokenomist.ai/api-documents/introduction ("API access is included with the Pro, API, and Enterprise plans"; plan table; "All data ... is intended for personal or non-commercial, non-redistribution use only"); https://tokenomist.ai/pricing (Free: "API : Call Per Month" No; Pro $69, 1,000 calls; Standard $249.95 with Point in Time -2Y/+2Y); https://tokenomist.ai/terms-api (5.1, 5.2, 7.1, 7.3(c), (l): no third-party applications "without our express approval"). Even Pro's 1,000 calls do not cover 1 call per covered coin per day (about 1,500-2,200 a month).
3. **CryptoRank.** https://cryptorank.io/public-api/pricing (Sandbox $0: no unlock rows; "Token unlocks & vesting schedules" from Pro $475/month); https://cryptorank.io/public-api/token-unlocks (each unlock endpoint tagged `pro`).
4. **CoinMarketCal.** https://coinmarketcal.com/developer/docs/events (`categories` filter "Standard+ only; Free requests ... return 403"; `description` null on Free; window 7 days on Free; response has no amount field); https://coinmarketcal.com/developer (Free plan: next 7 days, top 100, 3k/month, 24 h delayed, "Usage rights: Internal only").
5. **CoinMarketCap.** https://coinmarketcap.com/api/documentation/openapi.json: 111 paths, none matching unlock, vesting, supply schedule, event or calendar; the free Basic key covers latest market data only (https://coinmarketcap.com/api/pricing).
6. **Mobula.** https://docs.mobula.io/pricing (Free: 10,000 credits, 1 RPS); https://docs.mobula.io/rest-api-reference/endpoint/metadata.md (`release_schedule[]` with `allocation_details`, `tokens_to_unlock`, `unlock_date`); https://docs.mobula.io/rest-api-reference/introduction.md ("You can test all endpoints using demo-api.mobula.io without any signup"); https://docs.mobula.io/legal/terms-of-service.md (updated 13 Aug 2026; clause 1 "personal or commercial purposes"; clause 3 no circumventing limits; clause 4 limited licence; no storage clause). Sample (18-11-26): `GET https://demo-api.mobula.io/api/1/multi-metadata?symbols=<73 symbols>` -> HTTP 403, 93 bytes, the message above. The documentation and the server disagree; whether a free key gets the endpoint is unverified. Mobula does not say where its schedules come from.
7. **DropsTab.** https://api-docs.dropstab.com/llms.txt and https://api-docs.dropstab.com/reference/allbycoinslug.md (`/api/v1/tokenUnlocks/{coinSlug}`, key header `x-dropstab-api-key`); https://dropstab.com/products/commercial-api (plans from $19; no free plan); Builders Program "free access ... for a maximum of 3 months" (https://news.dropstab.com/research/how-to-get-free-crypto-data-with-drops-tab-builders-program, from search; the page now 404s).
8. **Messari.** https://docs.messari.io/api-reference/permissions (Token Unlocks: Enterprise); https://docs.messari.io/user-guides/intel/token-unlocks (legacy API "in maintenance mode").
9. **On-chain.** Sablier publishes free endpoints (https://docs.sablier.com/api/lockup/endpoints: Envio `indexer.hyperindex.xyz/53b7e25/v1/graphql`; The Graph testing URLs, "rate-limited to 3000 queries per day"); indexer code GPL-3.0 (github.com/sablier-labs/indexers). One query for `LockupStream` by the asset addresses of ENA, ONDO, UNI, LINK, AAVE, PEPE, SHIB, ZRO, MORPHO, WLFI, SKY, WLD, POL (Ethereum), ARB (Arbitrum), MNT and CRO: ARB 726 streams (5 still running), LINK 7, SHIB 8, PEPE 3, WLD 3, ZRO 3, UNI 1 (+4 testnet), all others 0. Large projects do not vest through Sablier; their schedules sit in their own contracts (one reader per contract, ABI read per project) or off-chain. XRP is a notable exception: Ripple's monthly escrow releases are ledger objects readable through the public XRPL API [INFERENCE, not requested]. Hedgey was not sampled.
10. **Owner-curated file.** Shape that fits this plan without new contracts [INFERENCE, for PLAN to confirm]: a reviewed file next to `unlock_annotations.json` (for example `api/data/pair_trading/unlock_schedules.json`), one entry per coin with status, events (date or span, tokens, recipient label quoted from the source, kind), a link per event to a page the project controls, and `reviewed_at`. The daily one-shot archives a projection of that file under its own `source_id` folder exactly like any other source, so `moved` / `resized` / `added` / `removed` work unchanged. An optional daily watcher could store only the HTTP status, `Last-Modified`, `ETag` and a SHA-256 of each cited page (no copy) and list changed pages for review, limited to sites whose robots and terms allow it and never through a bot check. Effort: high once (one research pass per coin, owner review of each entry), then a review only when a watched page changes or a coin enters the universe. Risk: coverage and freshness depend on the review; a revision is dated when it was found.

#### Top recommendation

Build the unlock archive on the **owner-curated primary-source file** (rank 1), seeded from the 65 primary-source links in the 37 matched adapter files (re-read at the source, nothing copied from the adapters), with on-chain readers (rank 3) only where they prove a schedule exactly (XRP escrow first). Coverage estimate: a status for all 73 coins with ids; dated unlock events for about 40-50 of them [INFERENCE: the 37 adapter coins plus documented schedules such as WLFI, PI, NIGHT, CC; rule-based issuers such as BTC, LTC, DOGE, BCH, XMR, ZEC, ETC and KAS become one `continuous-emission` row each; EURC and exchange tokens with no vesting (for example LEO, OKB, BGB, KCS, GT) read "no schedule published"]. In parallel, one cheap check: the owner creates a free Mobula key and runs one call; if the free plan really serves `release_schedule`, it becomes a second, automated `source_id` (no cliff/linear field, so its events show kind "as published").

#### Owner decision request (ANSWERED 2026-11-18: a yes; b Mobula not pursued; c yes; d no; plus on-chain checks where provable, XRP escrow first; AC-15 dating accepted)

> **Phase 06 Stage 1: unlock schedules without DefiLlama.** No free API gives unlock schedules under terms that allow a daily automated copy: Tokenomist, CryptoRank, DropsTab and Messari charge for it (Tokenomist also forbids storing without written consent), CoinMarketCal has no token amounts, CoinMarketCap and CoinGecko have no unlock data, and DefiLlama's open-source adapter code has been taken off GitHub (the copies left have no licence). Choose:
>
> a. **Curated schedule file (recommended).** We write each coin's unlock schedule from the project's own documents, one link per event; you review it; the daily archive snapshots it, and every change is recorded with its date. Expected: a status for all coins, dated unlocks for about 40-50. Note: a "revision" will then mean a change we found on that date, not the source's own publication date. Is that acceptable for the revision history (AC-15)?
> b. **Also try Mobula's free key** (you sign up at admin.mobula.io; free plan, terms allow personal use and keeping data). Its keyless test server answered "API access is unavailable on the Free plan", so it may not work; one test call settles it.
> c. **Optional page watcher**: once a day, record only whether each cited project page changed (no copy kept), to prompt a review. Yes or no?
> d. Or keep the earlier options (ask DefiLlama for permission; pay for an API, which changes the free-only rule).

### Stage 1 Replan (PLAN-SUPPLEMENT, 18-11-26)

Worker P06Replan, model Opus, worktree `C:/Users/jamir/Documents/my_site-pair-trading` at `f2df7928`, branch `claude/pair-trading-p02-collection`. Plan and process documents only: no source code, no provider data call, no push, no commit. Read: this plan, REF 6, 11.4, 12 and 14, the registry's Phase 06 rows, the umbrella's B-11 and Owner Decisions; documentation pages only: xrpl.org "Public Servers", xrpl.org "Escrow" ledger entry, the `xrplcluster.com` home page (fair-use notice).

#### Owner decisions (2026-11-18, through Main)

| Question | Answer |
|---|---|
| Unlock-schedule source | Curated schedule file built from each project's own tokenomics documents; one primary-source link per event; the owner reviews entries in batches; the daily job snapshots the file so every change is dated |
| Page watcher | Yes: records only whether each cited project page changed (status, `ETag`/`Last-Modified`, hash); no copy of the page is kept |
| On-chain checks | Yes, where a schedule is provable on chain; XRP escrow first; an evidence check, not a replacement |
| AC-15 revision dating | "Changed on the date we found it" accepted |
| Mobula | Not pursued |
| DefiLlama | Rejected (emissions file 17-11-26; the paid Pro API is not bought) |
| Supply input | Unchanged: CoinGecko `/coins/markets`, free Demo key in `PAIR_TRADING_COINGECKO_DEMO_KEY`, `collect` and `retain`, `retain_raw` no, `display` asked at Stage 2, daily 12:00 local with catch-up |

#### What changed in this plan

- Design decisions 1, 3 to 8, 10 and 12 rewritten; 16 to 20 added (file schema, curation workflow and approval per entry, page watcher, XRPL escrow check, exit codes).
- Stage 1 checklist: the DefiLlama adapter steps (old S1-A1 to S1-A3) and the emissions dry-run shape pin (old S1-D2) are removed. New order: S1-A curated file, validator and review script; S1-B archive store (unchanged); S1-C CoinGecko supply adapter (was S1-A4, S1-A5); S1-D XRPL escrow reader; S1-E page watcher; S1-F daily one-shot; S1-G curation batches (B01 before the first real run); S1-H owner-PC start.
- Stage 2: the annotation file is dropped (flags live in the curated file); kinds come from the file, no mapping table; revisions by `event_id`; the REF 11.4 coverage states are kept through a mapping; curation completeness joins the Stage 2 exit.
- Entry Gate, Exit Gate, Acceptance Criteria, Verification Evidence, Blockers, Blast Radius, Touchpoints, Public Contracts and Resume handoff updated.
- Same batch: REF 6 unlock-source rows and REF 12 rewritten; registry Phase 06 rows renamed; umbrella B-11 resolved and the Phase 06 Owner Decisions rows updated. Main commits.

#### Decision Summary (replan)

| Decision | Choice | Rejected | Why |
|---|---|---|---|
| File layout | One file per coin under `api/data/pair_trading/unlock_schedules/` | One file for every coin | Review and approval per entry map to one file each; small diffs; archive members per coin as planned. |
| What is approved | Each coin entry, with a content hash | Each event; a batch as a whole | The owner reviews coins; the hash stops an edited entry from staying approved silently. |
| Unapproved content | Never effective; the coin reads "awaiting review" | Fall back to the last approved copy in the archive | Simple and honest; in the normal flow an edit is approved in the same commit. |
| Revision identity | Stable `event_id` | Matching by date and tokens (old decision 5) | The file is ours, so identity can be exact; a change in both date and amount is no longer split into removed plus added. |
| Archived content | Exact bytes of each coin file plus a manifest | A projection | Our own reviewed content; the schema is the allow-list. |
| Flags | In the curated event with a project link | Separate `unlock_annotations.json` | No third-party archive left to annotate; one file to review. |
| Page check | `HEAD`, else `GET` hashed and discarded | Page copies or text diffs | Owner rule: no page copy; a fingerprint is enough to prompt a review. |
| Robots and refusals | RFC 9309, honest User-Agent, a refusal ends that host's run | Retry, header change, browser | D-16 and the owner's rule. |
| XRPL server | Candidate `xrplcluster.com` (free for non-commercial use) | Ripple `s1`/`s2` | Ripple marks its servers as not for sustained use; the owner approves one after S1-0.7. |
| On-chain role | Evidence check feeding the review list | Replace the curated XRP schedule | Owner: an evidence check, not a replacement. |
| Source ids | `curated-unlock-schedules`, `unlock-page-watch`, `xrpl-escrow`, plus `coingecko-supply` | Reusing `defillama-emissions` | Each source has its own approval, status row and archive folder. |

#### Inner Loop Refresh Note (PLAN-SUPPLEMENT, 18-11-26)

Sections changed: listed under "What changed in this plan". The S1-0.1 drift findings (D1-D10: `gated_client`, `record_status`, `os.link` for first-write-wins, universe reader, ignore rule, exit codes, launcher, daily trigger) and S1-0.3 still hold. S1-0.2 and S1-0.2a are answered history. The key-tree dry run of S1-0.4 now applies to `coingecko-supply` and `xrpl-escrow` only. Open before PVL: S1-0.5 (test baseline) and S1-0.7 (XRPL method page and server terms re-read, the Ripple-controlled page that names the escrow accounts, endpoint approval request).

#### Owner items (draft for Main to present)

> **Phase 06 Stage 1 after your 18-11 choice: four short items.**
>
> 1. **XRP Ledger server.** We plan to read Ripple's XRP escrows once a day from `xrplcluster.com` (listed on xrpl.org, free for non-commercial use, no key). Approve it once our check of its terms is done, or name Ripple's own `s2.ripple.com` instead (Ripple says it is not meant for sustained use)?
> 2. **XRP in the first batch?** XRP is not among the 37 coins with lead links, so in your order it would come in batch 6. Recommended: add it to batch 1, so the escrow check runs from the start.
> 3. **CoinGecko Demo key.** Please confirm that `PAIR_TRADING_COINGECKO_DEMO_KEY` is set in the private environment on the PC (do not send the value). Without it the supply snapshot records "Demo key not set" every day.
> 4. **How batch review works.** Each batch comes as one table per coin (dates, amounts, the project's own recipient wording, kind, link). You answer per coin: approve, or change with a reason. Approving a batch also approves the daily page check of the project sites that batch cites. A coin's change history starts on the day its entry is approved.

---

## Phase Completion Rules

A phase is NOT complete until:

1. **Integration Test** - Works with other system pieces
2. **Manual Test** - User can perform the action
3. **Data Verification** - Database/state changes confirmed
4. **Error Handling** - Failure cases handled gracefully
5. **User Confirmation** - User says "it works"

Status meanings:
- ⏳ PLANNED - Not started
- 🔨 CODE DONE - Written but not E2E tested
- 🧪 TESTING - Currently being tested
- ✅ VERIFIED - Tested AND confirmed working (user confirmed)
- 🚧 BLOCKED - Has issues

After each phase, document:
- [ ] What was tested manually
- [ ] Data verified in the store (show command + result)
- [ ] Errors encountered and fixed
- [ ] User confirmation received

Stage rule: Stage 1 ends in "Stage 1 accepted" (recorded in the report and in the umbrella's Current Execution State by UPDATE PROCESS), not in VERIFIED. The phase is ✅ VERIFIED only after Stage 2, with real data from approved sources for every criterion it owns and every supply family at its minimum. A blanket "unavailable" or "source not approved" block does not count.

---

## Entry Gate

Stage 1:

- Phase 01 is ✅ VERIFIED (17-11-26: source gate, status recorder, universe reader, identity registry, `sources.json`).
- This plan's `## Validate Contract` is written by vc-validate-agent (PVL) and covers Stage 1. Today it is a placeholder, so EXECUTE is blocked.
- The owner said "ENTER EXECUTE MODE" for Phase 06 Stage 1.
- Owner decisions of 2026-11-18 recorded (curated unlock source, page watcher, on-chain checks with XRP first, AC-15 dating). Done in this plan, REF 6 and 12, the registry and the umbrella.
- Approvals for the live steps (S1-G, S1-H). Steps S1-A to S1-F run on fixtures and wait for none:
  - `curated-unlock-schedules`: chosen by the owner 2026-11-18. The first real snapshot needs batch B01 approved entry by entry (S1-G).
  - `unlock-page-watch`: approved in principle 2026-11-18. Its hosts are exactly the project domains cited by approved entries and are approved with each batch; no host is called before its batch is approved.
  - `xrpl-escrow`: one public server validated at S1-0.7 (method documentation and terms read) and approved by the owner with `collect` and `retain`, `retain_raw` no, `display` no in Stage 1. Without it the reader is built and tested on fixtures, the live check is recorded as waiting, Stage 1 can still be accepted, and the item moves to the Stage 2 entry.
  - `coingecko-supply`: approved 2026-11-17 (`collect`, `retain`, `retain_raw` no). The owner confirms that `PAIR_TRADING_COINGECKO_DEMO_KEY` is set in the private environment on the PC before S1-H3 (presence only, never the value).
- A work branch from the agreed base that does not disturb Phase 02's preparation; Stage 1 edits no shared entry file except its own `sources.json` rows (`curated-unlock-schedules`, `unlock-page-watch`, `xrpl-escrow`, `coingecko-supply`, and the `defillama-emissions` rejection record; registry: the one allowed overlap). A saved test baseline for that base.

Stage 2:

- Phases 01 and 02 are ✅ VERIFIED and Stage 1 is accepted with the archive running daily. In the default order Phases 03, 04, 08 and 05 are also VERIFIED.
- The validate-contract is refreshed by vc-validate-agent for Stage 2 (a Stage 1 contract does not cover Stage 2).
- The owner said "ENTER EXECUTE MODE" for Phase 06 Stage 2.
- Source approvals, one per source, with `collect`, `retain`, `display`: `curated-unlock-schedules` and `coingecko-supply` extended to `display` (CoinGecko figures shown with "Powered by CoinGecko" next to them); `xrpl-escrow` if it was still open at Stage 1 close; per supply family the sources validated at Step S2-0. A family's adapter step does not start without its approval.
- An owner-approved row in `api/data/pair_trading/budget_shares.json` for each borrow venue host (`api.bybit.com`, `www.okx.com`) (REF 9; CR-05-1 resolved 17-11-26). A host that already has a row (from Phase 02, 04 or 05) is used at its approved share unless the owner approves a changed share; a host without a row gets one added by this phase while it holds the file, after Step S2-0.5 records its caller inventory and the owner approves the share. `budget.py` is never edited.
- Supply inputs (REF 12.1) archived daily from an approved source since Stage 1 (or from the day of a late approval) before Step S2-B's live check.
- Curation batches B01 onward approved or in progress (S1-G); completeness is a Stage 2 exit condition (S2-I5), not an entry condition.
- A work branch from the agreed base with a saved test baseline (pytest, vitest, tsc, island build, the section's E2E specs, `pairs.spec.ts`).

---

## Blast Radius

Exact list: `phase-blast-radius-registry.md`, section "Phase 06". Summary:

- Stage 1, new: `api/data/pair_trading/unlock_schedules.py` and the reviewed folder `api/data/pair_trading/unlock_schedules/<coin_id>.json` (filled batch by batch); `api/scripts/pair_trading_unlock_review.py`; `api/data/pair_trading/supply_archive.py`, `supply_inputs_coingecko.py`, `onchain_xrpl_escrow.py`, `unlock_page_watch.py`; `api/scripts/pair_trading_archive_supply.py`; `deploy/pair-trading/start-pair-archive.ps1`, `register-archive-task.ps1`, `README-archive.md`; `api/tests/pair_trading/test_unlock_schedules.py`, `test_unlock_schedules_committed.py`, `test_unlock_review_script.py`, `test_supply_archive.py`, `test_supply_archive_script.py`, `test_supply_inputs_coingecko.py`, `test_onchain_xrpl_escrow.py`, `test_unlock_page_watch.py`, `fixtures/supply/schedules/**`, `fixtures/supply/archive/**`, `fixtures/supply/inputs/**`, `fixtures/supply/xrpl/**`, `fixtures/supply/watch/**`. Edited: this phase's `sources.json` rows only (`curated-unlock-schedules`, `unlock-page-watch`, `xrpl-escrow`, `coingecko-supply`, `defillama-emissions` as a rejection record).
- Stage 2, new: `api/data/pair_trading/supply_staking_<chain>.py`, `supply_exchange_balances.py`, `supply_borrow_<venue>.py`, `supply_transfers.py`, `supply_buyback.py` (each only with a validated, approved source), `supply_store.py`; `api/analytics/pair_trading/supply.py`, `unlock_measures.py`, `unlock_revisions.py`; `api/models/pair_trading/supply.py`; `api/routers/pair_trading/supply.py`; `api/scripts/pair_trading_seed/supply.py`, `pair_trading_probe_supply.py`; `api/tests/pair_trading/test_unlock*.py`, `test_supply*.py`, `fixtures/supply/**`; `web/components/pair-trading/supply/**`, `web/lib/api/pair-trading/supply.ts`, `web/lib/types/pair-trading/supply.ts`, `web/e2e/pair-trading-supply.spec.ts`, vitest. No annotation file: the flags live in the curated file (decision 8).
- Stage 2, edited by transfer, own lines only: `api/routers/pair_trading/__init__.py`, `api/scripts/seed_e2e_pair_trading.py`, `sources.json` (this phase's rows), `api/tests/pair_trading/no_verdict.py`, `test_no_verdict_contract.py`, `web/components/pair-trading/coin/CoinDetail.tsx` (one mount), `api/data/pair_trading/budget_shares.json` (one row per borrow host that has none). Stage 2 also extends this phase's own Stage 1 files (`pair_trading_archive_supply.py`, `README-archive.md`), and curation batches keep adding coin files to `unlock_schedules/`.
- Risk tier: RT4 in both stages (a scheduled process on the owner's PC, new external hosts, irreversible stored data), plus Playwright in Stage 2. No new dependency; no `.gitignore` edit; no change to `web/playwright.config.ts`.
- Not touched: everything in the registry's forbidden list; `common.py`, `events.py`, `selection.ts` (frozen); every Phase 02 file including `budget.py`, `bar_store.py` and `identity.json` (read only); `web/app/pair-trading/layout.tsx`, the pages, `views.ts`, `SectionNav.tsx`; the perp lane and `cache/perp/**`; `deploy/README.md`, `deploy/register-tasks.ps1`.

---

## Implementation Checklist

Each step ends with its own test gate; fix inside the step before moving on. Names are from the contracts REF; do not rename.

### Stage 1 - curated schedule file, daily archive, page watcher, XRPL check, supply snapshot

#### Step S1-0 - Research (RESEARCH loop step; present findings and STOP)

No data endpoint is called in this step.

- [x] S1-0.1 Re-read REF 6, 12.1, 14, the Phase 01 report and the built `sources.py` (`permits`, `record_status`), `universe.py` and `cache.py` helpers; record drift. (17-11-26: drift D1-D10 under "Stage 1 Research Findings"; still valid 18-11-26.)
- [x] S1-0.2 Emissions source, read-only. (17-11-26: documented only as paid Pro; terms clause 8.9 conflict. History only: rejected by the owner 2026-11-17.)
- [x] S1-0.2a Supply inputs (REF 12.1), read-only. (17-11-26: B recommended; owner chose B with a free Demo key 2026-11-17.)
- [x] S1-0.3 Confirm with `git check-ignore` (read-only) that the archive path is ignored by the existing rule, and read `api/scripts/snapshot_liqtide.py` for the exit-code contract and `deploy/start-collector.ps1` for the launcher pattern. (17-11-26: ignored by `.gitignore:18`; D7-D9.)
- [x] S1-0.4 Shape pin without committing third-party data: key-tree dry run and hand-made fixtures. (17-11-26; from 18-11-26 it applies to `coingecko-supply` and `xrpl-escrow` only; the curated file needs no pin, its schema is ours.)
- [x] S1-0.6 Alternative unlock sources and the owner's pick. (17/18-11-26: "Alternative unlock sources"; owner chose the curated file 2026-11-18; "Stage 1 Replan".)
- [ ] S1-0.7 XRPL, read-only: the `account_objects` method page (request fields `account`, `type`, `ledger_index`, `limit`, `marker`; response shape), the `Escrow` entry page (read 18-11-26), the candidate server's terms beyond its fair-use notice (`xrplcluster.com`, read 18-11-26: "Free for non-commercial use", dynamic rate limiting), and the Ripple-controlled page that names Ripple's escrow-owning accounts (needed for the XRP entry). Propose the `xrpl-escrow` row (`docs_url`, `hosts`, `key_required` false, `stale_after_seconds` 172800) and present the approval request. No ledger request.
- [ ] S1-0.8 CoinGecko Demo key, read-only: re-read the Demo documentation for the base URL and the key header, and `/coins/markets` with `ids` (at most 250 per request); record the `coingecko-supply` row values (`docs_url`, `hosts` `["api.coingecko.com"]`, `key_required` true, `stale_after_seconds` 172800).
- [ ] S1-0.5 Record the test baseline. Present findings and the owner items to the owner. PAUSE.

#### Step S1-A - Curated schedule file, validator, review script

- [ ] S1-A1. `api/data/pair_trading/unlock_schedules.py`: `load_schedules(root=None, *, identity=None) -> CuratedSet` (per coin: the parsed entry or the parse error, `effective`, problems; a universe coin with no file reads `not-yet-researched`; a missing folder means no entries), `validate_entry(entry, *, coin_ids, today) -> list[Problem]` (every rule of decision 16), `content_sha256(entry)` (canonical JSON without `review`), `effective_entries(curated)`, `cited_urls(curated) -> list[CitedUrl]` (url, host, coin id, event ids), `project_hosts(curated, batch=None)`. Pure, no network, no environment name (tests pass `root`).
- [ ] S1-A2. `api/scripts/pair_trading_unlock_review.py`: `show --batch <id>` (per coin a table with every event field, the validation result and the hosts the watcher would add; no network), `approve --batch <id> --coins <ids> --record-ref <ref> --on <date>` (writes the `review` block with `approved_by = "owner"` and the content hash; refuses an invalid entry, a coin outside the batch and a future date; never changes an event), `check` (validates the whole folder; non-zero exit on any problem).
- [ ] S1-A3. `test_unlock_schedules.py` on hand-made fixtures under `fixtures/supply/schedules/**` (fictional project, hosts under `.test`, invented values): one valid and one invalid case per decision 16 rule; a float `tokens` and an unknown field are rejected; the content hash is stable under key order and whitespace; an edit after approval makes the entry not effective; an entry citing a host outside `project_domains` is invalid; `computed-from-stated-share` without its inputs is invalid; a flag without `flag_source_url` is invalid; a duplicate `event_id` is invalid.
- [ ] S1-A4. `test_unlock_review_script.py`: `show` prints every event field and opens no socket; `approve` writes a hash equal to `content_sha256`; each refusal; `check` fails on a planted problem.
- [ ] S1-A5. `test_unlock_schedules_committed.py`: the real folder (read only): every file valid; every `approved` entry effective; every `coin_id` in the real `identity.json`; every host of an approved entry present in the `unlock-page-watch` row of the real `sources.json`. Green with an empty folder.
- [ ] S1-A6. Run the touched test files - green.

#### Step S1-B - Immutable archive store

- [ ] S1-B1. `api/data/pair_trading/supply_archive.py`: `write_member(source_id, date, member, payload, meta)` (refuses when the member exists; temporary name, then `os.link`, D3), `write_run(source_id, date, run)`, `read_day(source_id, date)`, `dates(source_id)`, `gaps(source_id)`, `latest(source_id)`, `first_date(source_id)`. Writing to any date other than the current UTC date is refused. The store keeps read or fetch time, HTTP modification time and the source's own data timestamps as separate fields.
- [ ] S1-B2. `test_supply_archive.py` with a module-level autouse fixture depending on `isolated_cache`: write then read back across the file boundary; a second write of the same member is refused and the bytes on disk are unchanged (hash compared); a same-day rerun adds only a missing member; a write to yesterday's folder is refused; a skipped date appears in `gaps()`; an interrupted write leaves no partial member; no raw body is written for a network source (`retain_raw` no).
- [ ] S1-B3. Run the touched test file - green; verify isolation with the `--setup-show` count check (all-tests.md rule 10).

#### Step S1-C - Supply-input adapter (`coingecko-supply`)

- [ ] S1-C1. `api/data/pair_trading/supply_inputs_coingecko.py`: `fetch_supply(coin_ids)` (one batched request per page of at most 250 ids), `project_supply(raw)` with the REF 12.1 allow-list (`coin_id`, `circulating_supply`, `max_supply`, `total_supply`, `observed_at`, in tokens; nothing else). Client only through `sources.gated_client("coingecko-supply", "collect", ...)`; the key is read from `PAIR_TRADING_COINGECKO_DEMO_KEY` at call time and sent as CoinGecko documents; unset key = no request and the failure "Demo key not set"; stops at the first 429.
- [ ] S1-C2. `test_supply_inputs_coingecko.py`: no client for a `pending` source; ids not tickers (a same-ticker different-id fixture row is ignored); `max_supply` stated as none stays `None`, not 0 and not total supply; a price or market-value field in the fixture is absent after projection; a 429 stops the run and is recorded; with the key unset nothing is requested; a planted fake key appears in no written file and no captured log line; opt-in `-m integration` shape pin. Run - green.

#### Step S1-D - XRPL escrow reader (`xrpl-escrow`)

- [ ] S1-D1. `api/data/pair_trading/onchain_xrpl_escrow.py`: `fetch_escrows(accounts)`, `project_escrows(raw)`, `compare(xrp_entry, escrows) -> EscrowCheck` per decision 19; client only through `sources.gated_client("xrpl-escrow", "collect", ...)`; accounts only from the effective XRP entry; at most 20 requests per run.
- [ ] S1-D2. `test_onchain_xrpl_escrow.py` on hand-made fixtures with the documented field names: no client for a `pending` source; no request when the XRP entry is not effective (`not-effective-yet`); two pages joined through `marker`; drops to XRP exact (`"1000000000000000"` drops = `"1000000000"` XRP); Ripple Epoch golden values (`0` = `2000-01-01T00:00:00Z`, `545354132` = `2017-04-12T23:15:32Z`); a token amount object is `not-xrp` and ignored; each comparison outcome (`matches`, `differs`, `no-onchain-counterpart`, `onchain-only`); a field outside the allow-list is absent after projection; a 429 stops the run; the request cap holds; opt-in `-m integration` shape pin. Run - green.

#### Step S1-E - Cited-page watcher (`unlock-page-watch`)

- [ ] S1-E1. `api/data/pair_trading/unlock_page_watch.py` per decision 18: `plan(curated, approved_hosts) -> list[CitedUrl]`, `check_host(host, urls, *, transport, clock) -> list[PageRecord]`, `changes(earlier, later) -> list[ReviewItem]`; client only through `sources.gated_client("unlock-page-watch", "collect", ...)`.
- [ ] S1-E2. `test_unlock_page_watch.py` with a fake transport and a fake clock: robots 2xx disallow = no request, 4xx = allowed, 5xx or unreachable = all disallowed; `HEAD` with an `ETag` = no `GET`; `HEAD` 405 = one `GET`; a marker string planted in a fake body is found in no written file and no captured log line; 403 with `cf-mitigated: challenge` = `refused`, no retry, the host's other URLs `skipped-host-refused`; 429 the same; at least 10 s between requests to one host and a larger `Crawl-delay` honoured; the 31st URL of a host is `deferred`; the 30-minute stop; a redirect to another host is not followed; a host outside the row and a URL of a non-effective entry get no request; each change kind gives a review item naming the citing coins and events; `content-varies-each-fetch` after three checks; the 10 MB cap gives `too-large`. Run - green.

#### Step S1-F - Daily one-shot

- [ ] S1-F1. `api/scripts/pair_trading_archive_supply.py`: one run = load the eligible list from the Phase 01 universe; write the curated snapshot (`universe.json`, `schedules/<coin_id>.json`, `manifest.json`; no network); then the CoinGecko supply snapshot; then the XRPL check; then the page watcher (last, time-boxed); each into its own source folder with its run file; record each source's status through `sources.record_status`. One coin, URL or source failing never stops the others. `curated-unlock-schedules` and `coingecko-supply` are required sources; `xrpl-escrow` and `unlock-page-watch` still `pending` are skipped and recorded without changing the exit code. Modes: default; `--dry-run` (validates the curated folder and prints counts; prints the key tree of each approved network source; lists the planned URLs per host without any request; writes nothing); `--review` (reads the archive only, no network, prints every open review item). Exit codes per decision 20.
- [ ] S1-F2. `test_supply_archive_script.py` (injected transports and clock): a full run writes every member once; a rerun the same day fills only missing members; a run on the next day starts new folders and leaves the first untouched; an invalid curated entry is archived, marked not effective and gives exit 2; with `coingecko-supply` `pending` the curated snapshot still runs, no supply member is written and the exit is 3; with `xrpl-escrow` and `unlock-page-watch` `pending` nothing is requested from them and the exit is unchanged; a failed supply snapshot leaves the curated members intact; `--dry-run` writes nothing and opens no socket for the watcher; `--review` lists the items of the newest `review_needed.json` and opens no socket.
- [ ] S1-F3. Run the touched test files - green.

#### Step S1-G - Curation batches (B01 before the first real run; later batches continue past Stage 1)

- [ ] S1-G1. Batch B01 researched by a curation worker (Opus) per decision 17 (plus XRP if the owner moves it into B01); `pair_trading_unlock_review.py check` green; the `show` table presented to the owner. PAUSE for the owner's per-coin answers.
- [ ] S1-G2. Approved coins written with `approve`; B01's approved hosts added to the `unlock-page-watch` row; S1-A5 green; Main commits; the report records the batch (coins approved, coins changed with reasons, hosts added, the owner's words).
- [ ] S1-G3. Batches B02 to B08 the same way, one at a time, during and after Stage 1; they do not hold Stage 1 acceptance. Each batch also works the open review items of its coins (watcher and XRPL), or a review-only batch is run when no new coins remain.

#### Step S1-H - Owner-PC start

- [ ] S1-H1. `deploy/pair-trading/start-pair-archive.ps1`, `register-archive-task.ps1` (daily at 12:00 local with `StartWhenAvailable`; run by the owner, never by a worker), `README-archive.md` (what it calls, where the archive lives, that it is not in git and must be in the owner's backup, how to read `gaps()` and `--review`, the Demo key's variable name and never its value, and that a change to the curated file reaches the archive on the first run after the PC's checkout has it).
- [ ] S1-H2. This phase's `sources.json` rows written: `defillama-emissions` rejected (2026-11-17); `curated-unlock-schedules` approved (2026-11-18; `collect` = read the repo's own folder, `retain`; `display` asked at Stage 2); `coingecko-supply` approved (2026-11-17, `key_required` true); `unlock-page-watch` approved (2026-11-18) with B01's hosts; `xrpl-escrow` approved only if S1-0.7's request was approved, else `pending`.
- [ ] S1-H3. The owner confirms the Demo key is set, runs `start-pair-archive.ps1 -DryRun`, then the one-shot with `--dry-run`; the CoinGecko (and, if approved, XRPL) allow-lists and fixtures are finalised from the real key tree; S1-C and S1-D tests re-run green.
- [ ] S1-H4. Owner runs the first real snapshot. Recorded: date; curated coins by status and review state, invalid entries; supply coins covered, coins with no maximum supply, newest and oldest `observed_at`; XRPL escrows read and comparison counts, or `not-effective-yet` / pending; watcher URLs per outcome and refused hosts; exit code.
- [ ] S1-H5. HARD STOP: the owner registers the daily task. After the next day's scheduled run: two consecutive date folders for every running source, the first day's hashes unchanged, `gaps()` empty, the review list printed.
- [ ] S1-H6. Stage 1 gates once (Exit Gate, Stage 1), independent EVL, report section written, umbrella state updated through UPDATE PROCESS. Stage 1 accepted.

### Stage 2 - measures, kinds, revisions, supply families, drawer block

#### Step S2-0 - Research (RESEARCH loop step; present findings and STOP)

No data endpoint of an unapproved source is called.

- [ ] S2-0.1 Re-read REF 8.3, 8.6, 9 (share file rule), 11.4, 12 (12.1 supply inputs, 12.2 revisions, 12.3 payload and flags), 13, the Phase 02 report and the built `bar_store.py`, `budget.py`, `budget_shares.json`, `CoinDetail.tsx`, seeder runner, gate lists and this phase's Stage 1 modules (`unlock_schedules.py`, `supply_archive.py`); record drift.
- [ ] S2-0.2 From the real archive and the curated folder (local files, no network): kinds present in effective entries and the "unclassified" count; the `event_id` rule run over the real consecutive curated snapshots collected so far, with every `moved`, `resized`, `added`, `removed` it produces listed for a hand check against the curation record of that batch; coins per curation state and per REF 11.4 coverage state; batches still open; the open review items (watcher, XRPL).
- [ ] S2-0.3 Supply inputs, from the real archive (no network): coverage of circulating and maximum supply for the coins with an upcoming unlock, the `observed_at` ages, the units, and any coin whose schedule tokens and supply refer to different units (a redenomination without a ratio). If no supply-input source was approved during Stage 1, repeat the approval request here.
- [ ] S2-0.4 Staking: for the eligible coins on chains with their own stake, each chain's own documented public endpoint, what it reports (staked amount, total supply basis, unstaking queue or not), terms, limits. Propose the chains to ask approval for; at least two endpoints are needed for the minimum.
- [ ] S2-0.5 Exchange-disclosed balances: the documented `protocol/{exchange}` shape, which exchanges disclose which universe coins, terms; propose the exchanges. Borrow: Bybit and OKX documented margin endpoints, fields (rate, availability), weights, terms; undocumented endpoints stay out. For each borrow host without a `budget_shares.json` row: caller inventory (the P-PT-INV columns) and a proposed share with the arithmetic, for the owner's approval.
- [ ] S2-0.6 B-4 and B-5 search as described above; one recorded outcome per family.
- [ ] S2-0.7 Review the proposed minimums of REF 12.4 against what was found; a better-evidenced number is proposed through the contract owner, not written here.
- [ ] S2-0.8 Sampling cadence per family (default daily, in the archive one-shot) and staleness threshold per family, declared next to each adapter.
- [ ] S2-0.9 Record the test baseline. Present findings, the approval requests and, if it applies, the below-minimum question to the owner. PAUSE.

#### Step S2-A - Models

- [ ] S2-A1. `api/models/pair_trading/supply.py`: `UnlockEvent` (`id` = `<coin_id>:<event_id>`, `coin_id`, `kind`, `kind_text` marked `source_text`, `date`, `date_precision`, `end`, `tokens`, `tokens_derivation`, `recipient_label` marked `source_text`, `source_url`, `source_published_on`, `checked_at`, `schedule_recorded_on` (archive date of the snapshot used), `reconstructed_from: str | None`, `treasury_transfer: bool | None`, `relocked: bool | None`, `flag_basis`, `flag_source_url`, and the four `Sourced` measures `pct_circulating`, `pct_max_supply`, `usd_value`, `usd_vs_average_daily_volume` with their input facts: supply date, price, price date, venue, window start, window end, days used); `EmissionRate` (yearly tokens, `start`, `end`, `rate_basis`, and the same four measures); `UnlockRevision` (`change`, `first_seen_on`, `earlier`, `later`, the later value's `checked_at`); `ScheduleCoverage` exactly as REF 11.4; `CurationState` (`status`, `review_status`, `approved_on`, `batch`, newest `checked_at`); `SupplyFamilyBlock` (`family`, `measured` text key, `rows[]` each `Sourced` with the exchange or venue named, `method_text` marked `source_text` where the family has one, `covered_coins[]`); the four response models, each with `sources` and `generated_at`. No field for a threshold, a countdown or an expected move.
- [ ] S2-A2. `test_supply_models.py`: validators (a measure that is `ok` carries its input facts; flags are `None` unless `flag_basis` is given; a family row never has a cross-exchange total). Run - green.

#### Step S2-B - Four size measures

- [ ] S2-B1. `api/analytics/pair_trading/unlock_measures.py`: pure functions `pct_circulating`, `pct_max_supply`, `usd_value`, `usd_vs_average_daily_volume` per design decision 9, taking their inputs as arguments; one composing function that reads the archive, the newest archived supply-input snapshot dated on or before the computation date (REF 12.1) and `read_usd_bars`.
- [ ] S2-B2. `test_unlock_measures.py`, hand-computed golden values. Worked case: 10,000,000 tokens; circulating 400,000,000 gives 2.5%; maximum 1,000,000,000 gives 1.0%; a USDT-quoted daily close of 2.00 with a USDT/USD close of 0.999 gives a price of 1.998 US dollars and a value of 19,980,000 US dollars (20,000,000 would be the peg error and the test asserts it is not returned); a three-day fixture window with quote volumes 50,000,000, 60,000,000 and 70,000,000 and conversion closes 1.000, 0.999 and 1.001 gives 50,000,000, 59,940,000 and 70,070,000 US dollars, mean 60,003,333.33, ratio 0.33298. Further cases: circulating supply missing gives `unavailable-input` for that measure while the other three are unchanged; one conversion bar missing in the window gives `unavailable-input` with "1 day missing" and no shortened window; a missing price-date conversion bar gives `unavailable-input` for both dollar measures; a USD-quoted coin uses factor 1 with no conversion source; a USDC-quoted coin uses its own conversion series; a coin with no verified market gives `unavailable-input` for both dollar measures and the two supply measures still show.
- [ ] S2-B2a. Supply-input cases (REF 12.1): a snapshot dated after the computation date is never used; a snapshot older than the source's threshold gives `stale` with its date; `max_supply` stated as none gives `pct_max_supply` = `missing` with the reason while `pct_circulating` is unchanged; `total_supply` is never used; a coin with a redenomination that has no ratio gives `unavailable-input`; an unapproved supply-input source gives `unavailable-input` naming it.
- [ ] S2-B3. One test writes bars and conversion bars through the Phase 02 store writers and reads the measure back (store round trip). Run the touched test files - green.

#### Step S2-C - Kinds, coverage, flags

- [ ] S2-C1. In `api/analytics/pair_trading/supply.py`: `unlocks(coin_id)` building events and emission rates from the newest archived snapshot in which the coin's entry is effective, kinds as stated in the file (decision 6); `schedule_coverage()` with the decision 12 mapping; `curation()` per coin; `unlock_events(coin_ids, start, end) -> list[EventRecord]` (ids equal the ids in `/supply/unlocks`, `kind="unlock"`, month or quarter dates as a span with their precision, size per design decision 11, `revision` filled from Step S2-D).
- [ ] S2-C2. `test_unlock_kinds.py` on fixture entries with each kind: a one-off release is one dated event; a step change is one dated event of its own kind carrying the new rate; continuous emission is one yearly-rate row and produces no event and no `EventRecord`; a treasury-transfer row and a re-lock carry their flag with basis `project-statement` and its link; an event with `kind` null is shown "as published" with its `kind_text` and counted as unclassified; a `continuous-emission` coin is `zero-events`; a `no-schedule-published` coin, a `not-yet-researched` coin, a coin awaiting review and a universe coin with no file each read "no unlock schedule in the source" with their own reason and are in the named lists; an entry that is not effective contributes nothing.
- [ ] S2-C3. `test_unlock_events.py`: id parity with `/supply/unlocks`; range filtering; `schedule_coverage()` states and covered dates; a month-precision event has an `end`.
- [ ] S2-C4. Project-statement flags (REF 12.3) come only from effective curated events. The SPEC B3 cases (ARB, ZRO, ENA) carry a flag only where their batch found the project's own statement, with its link; a case without one keeps both flags `None`. `test_unlock_flags.py`: a flag with its basis and link is passed through unchanged; a non-null flag without a basis is impossible (the validator rejects the entry, so nothing is shown); flags never change tokens or dates.
- [ ] S2-C5. Run the touched test files - green.

#### Step S2-D - Revisions

- [ ] S2-D1. `api/analytics/pair_trading/unlock_revisions.py`: `diff(earlier_day, later_day) -> list[UnlockRevision]` per design decision 5 (by `event_id`); `revisions(coin_id)` over consecutive archived days on which the coin's entry was effective (a missed day or a day with the entry not effective is skipped, the revision's `first_seen_on` is the later day, and the gap is noted); `reconstructed_from(coin_id)` = the first archive date on which the entry was effective, attached to every event dated before it.
- [ ] S2-D2. `test_unlock_revisions.py`: two dated copies that differ in all four ways give exactly one `moved`, one `resized`, one `added`, one `removed`, each with the date first seen, the earlier value kept and the later value's `checked_at`; an event changed in both date and amount gives one `moved` and one `resized` with the same date; identical copies give nothing; a missed day and a not-effective day between copies are stated; events before the first effective snapshot carry the reconstructed label with that date; the latest values and the earlier values are both present in the response.
- [ ] S2-D3. Run the touched test file - green.

#### Step S2-E - Supply store and family adapters

- [ ] S2-E1. `api/data/pair_trading/supply_store.py`: `append_sample(family, coin_id, venue, observed_at, values, prov)` (forward-only, idempotent per sample time), `latest(...)`, `series(...)`, `coverage(family)`. `test_supply_store.py`: write then read back; first sample missing reads `not-collected-yet`; isolation fixture.
- [ ] S2-E2. One adapter per approved source, each with `sources.permits` first, an allow-list projection, a recorded-shape fixture test, a no-request-without-approval test and an opt-in `-m integration` pin:
  - `supply_staking_<chain>.py` per approved chain endpoint: staked amount, the supply basis the chain itself reports, unstaking queue where the chain exposes one (otherwise the queue reads `missing` with the reason).
  - `supply_exchange_balances.py`: disclosed-wallet balance per exchange and coin; exchanges kept apart.
  - `supply_borrow_<venue>.py` per approved venue: borrow rate and availability; `budget.acquire` before every request, `budget.report` after; a refused grant makes no request; its host has an approved `budget_shares.json` row (added by this phase if missing, with the owner's approval reference).
  - `supply_transfers.py`, `supply_buyback.py`: built only if Step S2-0.6 ended in outcome (a) for that family; `method_text` is stored verbatim.
- [ ] S2-E3. Extend `pair_trading_archive_supply.py` with one explicit sampling call per built adapter after the schedule archive; a family failing never stops the archive. Tests with injected fetch and clock.
- [ ] S2-E4. Run the touched test files - green.

#### Step S2-F - Evidence analytics, API, gate

- [ ] S2-F1. `supply.py :: evidence(coin_id)` (one block per built family: latest sample per exchange or venue, its date, `not-covered` for a coin outside the family's list, `source-unavailable` with the last good sample dated when the source failed) and `coverage()` (schedule coverage lists by name; each family's covered coins; nothing about a family that is not built).
- [ ] S2-F2. `api/routers/pair_trading/supply.py`: `GET /supply/unlocks?coin=`, `/supply/unlocks/revisions?coin=`, `/supply/evidence?coin=`, `/supply/coverage`; `coin` validated against the universe (404, 422); store reads only. One import and one include in the section router.
- [ ] S2-F3. `test_supply_router.py` (shapes; 404/422; a not-covered coin is `not-covered` and never 0; exchanges separate with no total field; `sources` and `generated_at`), `test_supply_evidence.py` (two exchanges with different values; a failed source keeps the dated last sample; a stale sample is marked).
- [ ] S2-F4. Gate lists: this phase's models, seeded requests and the source-text fields `recipient_label`, `kind_text` and `method_text` (`kind_text` needs its REF 13 listing first; requested from the contract owner 18-11-26). `test_no_verdict_contract.py`: green with a listed word inside `method_text`; red when "selling", "buying", "dumping" or "accumulation" is planted in a family's `measured` key, a reason, a `rate_basis` or an enum.
- [ ] S2-F5. Run the touched test files and the three existing guards - green, existing guard files unmodified.

#### Step S2-G - Web: components and the drawer block

- [ ] S2-G1. `web/lib/types/pair-trading/supply.ts`, `web/lib/api/pair-trading/supply.ts`.
- [ ] S2-G2. `web/components/pair-trading/supply/**`: unlock table (date, tokens, recipient label as source text, kind in words or "as published", the project link with its check date, the date the schedule was recorded, the four measures each under its own name with source and date, flags with their basis and link, the reconstructed label); emission-rate rows labelled "per year"; revision list (change, date first seen, earlier and later value); supply evidence table per family, named for what is measured, exchanges and venues in separate rows; coverage list with the curation reason per coin; the dated research note. Each missing value shows its state phrase. No size-based colour, no countdown, no wording about an expected move.
- [ ] S2-G3. `web/components/pair-trading/coin/CoinDetail.tsx`: one mount of the "Unlocks and supply" block. No other shared web file is edited.
- [ ] S2-G4. Vitest: each kind and the "as published" case; each measure `ok` and `unavailable-input`; "no unlock schedule in the source" with each curation reason; zero-event entry; each revision kind; `not-covered`, `not-collected-yet`, source unavailable since; API error keeps the last data with a dated note; rendered-copy check (the four reserved words and the gate list absent outside `data-source-text` elements). Mutation-check each distinct render branch once.
- [ ] S2-G5. Run `pnpm --filter web test` for the touched files and `pnpm --filter web exec tsc --noEmit --incremental false` - green.

#### Step S2-H - Seeder and E2E

- [ ] S2-H1. `api/scripts/pair_trading_seed/supply.py`: writes two curated archive days from fixture entries (through the real archive writer with an injected date), supply-input snapshots and supply samples, and relies on the Phase 02 seed for bars and conversion bars; runs the real analytics; `check()` fails with the missing states unless all are present: an event with all four measures on a USDT coin, one with circulating supply missing, one with a missing conversion day, each kind, an "as published" event, a treasury-transfer row, a re-lock, all four revision kinds, a reconstructed event, a `continuous-emission` coin, one coin per curation reason (`no-schedule-published`, `not-yet-researched`, awaiting review), each built family with a covered and a not-covered coin, two exchanges with different balances. One explicit call in `seed_e2e_pair_trading.py`.
- [ ] S2-H2. `web/e2e/pair-trading-supply.spec.ts`: open a coin's drawer from `/pair-trading`; the four measures show the manifest's values under their names; the missing-input measure reads "unavailable" while its neighbours show numbers; kinds are told apart; the revision list shows the earlier and the later value with the date; "no unlock schedule in the source" with its reason for each curation state; families show exchanges separately; a not-covered coin reads not covered; the research note is present with its date; no navigation link was added and the views are unchanged; visible text outside source-text elements contains no listed word.
- [ ] S2-H3. `test_seed_supply.py`: `check()` is proven to fail when a designed state is removed.
- [ ] S2-H4. Run the seeder test and `cd web && SCREENER_REFRESH_WORKER=0 pnpm test:e2e -- pair-trading-supply` - green.

#### Step S2-I - Owner-PC probes and family minimums

- [ ] S2-I1. `api/scripts/pair_trading_probe_supply.py` (owner-PC, refuses any unapproved source, respects the budget): one real call per approved source, shape compared with the adapter's allow-list, differences reported; writes a dated report under the cache root.
- [ ] S2-I2. Owner runs the probe and one full run of the extended one-shot. Recorded per family with coin names against REF 12.4: staking (3 universe coins from 2 chain endpoints, queue where exposed); exchange balances (2 exchanges, 3 universe coins each); borrow (1 venue, 5 universe coins); transfers and buyback or burn (1 approved source, 1 universe coin each, method text verbatim), or the BLOCKED record from Step S2-0.6.
- [ ] S2-I3. Real unlock evidence recorded: the four measures for at least one real upcoming unlock of a universe coin, with every input's source and date and the conversion bar used; the kinds present in the effective entries and the unclassified count; the real revision records produced since Stage 1 began, each checked against its batch record (a count of zero is a valid, stated result); the named lists per curation state.
- [ ] S2-I4. Any family below its minimum: phase 🚧 BLOCKED, question to the owner as set out under "B-4 and B-5". No workaround is built.
- [ ] S2-I5. Curation completeness: every universe coin with a CoinGecko id has an effective entry with a status other than `not-yet-researched`. A coin whose documents could not be read (bot checks, robots) is named with the pages tried; the owner decides per coin whether to keep the phase BLOCKED while research continues or to accept `not-yet-researched` for it. No coin is passed silently.

#### Step S2-J - Close

- [ ] S2-J1. Full gates once (Exit Gate, Stage 2).
- [ ] S2-J2. Proposed text for `deploy/README.md` and `process/context/data-sources/all-data-sources.md` handed to the Master Planner in the report; those files are not edited here.

---

## Acceptance Criteria

| ID | Criterion | Proven by |
|---|---|---|
| P06-1 (C-11, REF 12.1) | The curated schedule file is snapshotted daily exactly as it stood in the PC's checkout; a saved day is never rewritten; a missed day is a recorded gap; nothing archived is tracked by git | `test_supply_archive.py`, `test_supply_archive_script.py`; owner-PC record S1-H4, S1-H5; `git status` check |
| P06-2 (C-12) | No request to an unapproved source or host; fields outside each network adapter's allow-list never reach disk; the page watcher writes no page body, obeys robots and never retries or works around a refusal | `test_supply_inputs_coingecko.py`, `test_onchain_xrpl_escrow.py`, `test_unlock_page_watch.py`; each family adapter's test |
| P06-3 (AC-13) | Each unlock shows four separately named measures that match hand-computed values; the dollar ones use the dated conversion with no peg; a measure with a missing input reads "unavailable" and the others still show; no threshold, countdown or expected-move wording or colour | `test_unlock_measures.py`; `test_no_verdict_contract.py`; vitest and E2E |
| P06-4 (AC-14) | One-off releases, step changes and continuous emission are different kinds as stated in the curated file, emission as a yearly rate and not as events, an unstated shape shown "as published"; treasury transfers and re-locks are labelled only where the project states them, with the link; a coin without a schedule reads "no unlock schedule in the source" with its curation reason and is listed by name | `test_unlock_kinds.py`, `test_unlock_flags.py`; E2E; owner-PC record of real kinds and named lists (S2-I3, Hybrid) |
| P06-5 (AC-15) | A moved, resized, added or removed unlock is shown with the date the change was first seen in the archive (owner 2026-11-18: the date we found it) and the earlier value kept; history before a coin's first effective snapshot is labelled "reconstructed from the schedule as published on <date>" | `test_unlock_revisions.py`; E2E |
| P06-6 (AC-16) | Staking share and queue, disclosed exchange-wallet balances per exchange, labelled-wallet transfers, borrow figures and buyback or burn amounts are each named for what is measured, show which coins they cover, never use the four reserved words, and a coin outside coverage reads not covered, not zero | `test_supply_router.py`, `test_supply_evidence.py`; `test_no_verdict_contract.py`; E2E; owner-PC shape pins (Hybrid) |
| P06-7 (REF 12.4) | Every one of the five families has real data from an approved source at its minimum on the owner's PC; otherwise the phase is BLOCKED and with the owner | Step S2-I2 record or the BLOCKED record |
| P06-8 (REF 11.4) | `unlock_events` ids equal the ids in `/supply/unlocks` (`<coin_id>:<event_id>`); `schedule_coverage()` returns the pinned shape and states through the decision 12 mapping | `test_unlock_events.py` |
| P06-9 (AC-20, own sources) | A failed or stale supply source leaves the block open with that family marked and the last sample dated; other families unaffected | `test_supply_evidence.py`; vitest |
| P06-10 (surface) | The result is one block in the coin drawer; no page, tab or navigation link is added | E2E absence assertion |
| P06-11 (SPEC outcome 28) | The research note is shown with its date and limits and states no rule | vitest; E2E |
| P06-12 (Stage 1, owner 2026-11-18) | Every committed curated entry passes the schema; only owner-approved entries whose content hash matches are used; each approval names its batch, date and record | `test_unlock_schedules.py`, `test_unlock_schedules_committed.py`, `test_unlock_review_script.py`; batch records in the report (S1-G) |
| P06-13 (Stage 1, owner 2026-11-18) | The page watcher checks only cited URLs on approved hosts, keeps only status, `ETag`, `Last-Modified`, hash, byte count and time, and lists every change for review | `test_unlock_page_watch.py`, `test_supply_archive_script.py` (`--review`); owner-PC record S1-H4 |
| P06-14 (Stage 1, owner 2026-11-18) | The XRPL escrow check reads only approved accounts from one approved server and reports `matches`, `differs`, `no-onchain-counterpart`, `onchain-only` without changing the curated schedule | `test_onchain_xrpl_escrow.py`; owner-PC record S1-H4 (or the recorded waiting state) |
| P06-15 (Stage 2) | Every universe coin with a CoinGecko id has an effective curated entry, or the owner has decided each remaining coin by name | Step S2-I5 record |

AC mapping: AC-13 = P06-3 (live leg needs approved supply inputs, S2-I3); AC-14 = P06-4 (kinds and flags come from the curated file); AC-15 = P06-5 (dates are archive dates of effective snapshots, owner-accepted); AC-16 = P06-6 and P06-7. P06-12 to P06-14 cover the Stage 1 mechanisms the owner chose on 2026-11-18; they are this plan's criteria, not SPEC criteria.

---

## Exit Gate

Stage 1, run once after the last Stage 1 edit, from the repo root (RT4):

```bash
uv run --project api pytest api/tests/pair_trading/test_unlock_schedules.py api/tests/pair_trading/test_unlock_schedules_committed.py api/tests/pair_trading/test_unlock_review_script.py api/tests/pair_trading/test_supply_archive.py api/tests/pair_trading/test_supply_archive_script.py api/tests/pair_trading/test_supply_inputs_coingecko.py api/tests/pair_trading/test_onchain_xrpl_escrow.py api/tests/pair_trading/test_unlock_page_watch.py -q
# Expected: all passed

uv run --project api python api/scripts/pair_trading_unlock_review.py check
# Expected: exit 0 (every committed curated entry valid; approved entries effective)

UV_FROZEN=1 uv run --project api pytest api/ -q
# Expected: no failure beyond the saved baseline

git check-ignore -q api/data/cache/pair_trading/supply/archive/curated-unlock-schedules/probe && echo ignored
# Expected: ignored

git status --porcelain api/data/cache
# Expected: empty

git diff --stat <base>..HEAD -- api/main.py api/routers web .github .gitignore deploy/README.md deploy/register-tasks.ps1
# Expected: empty (Stage 1 touches no router, no web file, no shared deploy file)
```

- Steps S1-A to S1-H checked; batch B01 approved entry by entry and present as effective in two consecutive real daily snapshots on the owner's PC, the first day's hashes unchanged; the page watcher and the supply snapshot ran on both days; the XRPL check ran once live or its waiting state is recorded; the task registered by the owner.
- Independent tester re-ran the gates; the owner confirmed the archive folder and the backup note (User Confirmation for Stage 1).
- Stage 1 section of the report written. Result: Stage 1 accepted; phase status stays below VERIFIED.

Stage 2, run once after the last edit (RT4 plus Playwright):

```bash
uv run --project api pytest api/tests/pair_trading -q
# Expected: all passed

UV_FROZEN=1 uv run --project api pytest api/ -q
# Expected: no failure beyond the saved baseline

pnpm --filter web test
# Expected: no failure beyond the saved baseline

pnpm --filter web exec tsc --noEmit --incremental false
# Expected: exit 0

cd web && pnpm build:islands
# Expected: exit 0 (no island is added in this phase)

cd web && SCREENER_REFRESH_WORKER=0 pnpm test:e2e -- pair-trading-supply pair-trading-screen pair-trading-pair pair-trading-headlines pairs
# Expected: all pass; pairs.spec.ts and the earlier section specs unmodified by this phase

git diff --stat <base>..HEAD -- api/routers/pairs.py web/app/pairs web/components/pairs api/analytics/attention api/data/attention api/data/pair_trading/budget.py api/data/pair_trading/bar_store.py api/models/pair_trading/common.py api/models/pair_trading/events.py web/app/pair-trading web/lib/pair-trading/views.ts .github .gitignore
# Expected: empty

git status --porcelain api/data/cache
# Expected: empty
```

- All checklist items checked, including Step S2-I with its records; no archived day rewritten since Stage 1 (hash list in the report).
- Every supply family at its minimum with coin names, and each minimum's source approved.
- Curation complete (S2-I5) or each remaining coin decided by the owner by name; no open review item older than one batch without a recorded answer.
- Regression: the section's earlier E2E specs and `/pairs` pass unchanged.
- Independent tester re-ran the gates; the owner read the drawer block for three coins of his choice and confirmed (User Confirmation).
- Stage 2 section of the report written.

What green proves: AC-13 to AC-16 and this phase's part of AC-19 and AC-20; a curated schedule kept day by day as it stood, every entry approved by the owner with a project link per event; real figures from approved sources. What it does not prove: that a project's document is right or complete; that a change was found on the day the project made it (dates are the dates we found it); anything about price behaviour around unlocks; revisions before a coin's first effective snapshot; a schedule a project never published.

---

## Blockers That Would Justify BLOCKED Status

- Phase 01 not VERIFIED (Stage 1) or Phase 02 not VERIFIED (Stage 2); the validate-contract a placeholder or not refreshed for the stage; no "ENTER EXECUTE MODE" for the stage.
- No curated batch approved: the archive can run, but it holds no effective schedule, so Stage 1 cannot be accepted. Each day before a coin's entry is approved is history the archive does not hold for that coin; batches go to the owner as soon as they are ready.
- Curation incomplete at Stage 2 close (S2-I5) without the owner's per-coin decision.
- A project's own documents cannot be read without bypassing a bot check: that coin stays `not-yet-researched` with the pages tried; never worked around.
- A supply family below its real-data minimum, including B-4 or B-5 ending with no validated, approved source: BLOCKED and with the owner; never passed as "unavailable".
- No validated, approved supply-input source (REF 12.1), or none archived for the coins with an upcoming unlock: `pct_circulating` and `pct_max_supply` have no real data, so AC-13 cannot be proven on the owner's PC.
- No conversion source for a quote in use (Phase 02's P-PT-FX): the two dollar measures read "conversion unavailable" for those coins; if that covers every coin with an upcoming unlock, AC-13's real-data leg is blocked.
- No owner-approved `budget_shares.json` row for a borrow venue host: the borrow family cannot collect from that venue.
- A curated event whose release shape the document does not state is shown "as published" and counted; it blocks nothing unless every event of the real file is unclassified, in which case AC-14's real-data leg is BLOCKED and goes to the owner.
- `PAIR_TRADING_COINGECKO_DEMO_KEY` not set on the PC: no supply snapshot, so the percentage measures have no real input (as the supply-input blocker above).
- A needed edit falls outside the Phase 06 registry rows.
- An archived day would have to be rewritten to fix a format mistake: stop and ask; the earlier days stay as they are and the format change is versioned forward.

---

## Phase Loop Progress

Orchestrator reads this before deciding which subagent to spawn next. The canonical 7-step inner loop
`R → I → P → PVL → E → EVL → UP` SKIPS SPEC (SPEC ran once in the outer program loop). This phase runs
the loop twice, once per stage; the Stage 1 list must be complete before the Stage 2 list starts.

Stage 1 (curated file, archive, watcher, XRPL check, supply snapshot):

- [x] 1. RESEARCH — research-agent: Step S1-0 done; Phase 01 report read; test context loaded; plan drift checked; approval request shown to the owner (17-11-26: S1-0.1..S1-0.4; 17/18-11-26: alternative-source study S1-0.6; open: S1-0.7 XRPL method and terms, S1-0.8 Demo key documentation, S1-0.5 test baseline)
- [x] 2. INNOVATE — innovate-agent: archive layout and shape-pin method confirmed against the contracts REF; Decision Summary written (17-11-26); replan Decision Summary for the curated source (18-11-26)
- [x] 3. PLAN-SUPPLEMENT — plan-agent: this plan updated with research gaps; Inner Loop Refresh Note (17-11-26); replanned around the owner's 2026-11-18 unlock-source choice, Inner Loop Refresh Note (18-11-26)
- [ ] 4. PVL — vc-validate-agent: full V1-V7 for Stage 1; validate-contract written per `.claude/skills/vc-validate-findings/references/example-validate-output.md` (Status / Gate / Plan updates applied / Execute-agent instructions / Test gates / High-risk pack / Backlog artifacts / Known gaps / Accepted by); then STOP for the owner
- [ ] 5. EXECUTE — only after the owner's "ENTER EXECUTE MODE" for Phase 06 Stage 1; Stage 1 checklist done; per-step test gates green
- [ ] 6. EVL — independent tester: Stage 1 gates green; EVL HANDOFF SUMMARY written
- [ ] 7. UPDATE PROCESS — Stage 1 report section written, umbrella state updated ("Stage 1 accepted"), commit done; then STOP for the owner

Stage 2 (evidence):

- [ ] 1. RESEARCH — research-agent: Step S2-0 done; Phase 02 report and the real archive read; contract answers read; approval requests and any below-minimum question shown to the owner
- [ ] 2. INNOVATE — innovate-agent: event-identity rule checked on real snapshots, coverage mapping, sampling cadence confirmed; Decision Summary written
- [ ] 3. PLAN-SUPPLEMENT — plan-agent: this plan updated with the approved sources, the built families and research gaps; Inner Loop Refresh Note if sections changed (or "n/a — research clean")
- [ ] 4. PVL — vc-validate-agent: full V1-V7 for Stage 2; validate-contract refreshed; then STOP for the owner
- [ ] 5. EXECUTE — only after the owner's "ENTER EXECUTE MODE" for Phase 06 Stage 2; Stage 2 checklist done; per-step test gates green
- [ ] 6. EVL — independent tester: all gates green; regression checked; EVL HANDOFF SUMMARY written
- [ ] 7. UPDATE PROCESS — phase report completed, umbrella state updated, commit done; then STOP for the owner

**Validate-contract required before execute.** If step 4 (PVL) of the current stage is unchecked or `## Validate Contract`
reads "(placeholder — vc-validate-agent writes this section before EXECUTE)", the orchestrator must
spawn vc-validate-agent first. A partial contract missing Plan updates applied / Execute-agent
instructions / Test gates is treated as a placeholder, and a contract written for Stage 1 is a placeholder
for Stage 2. This program is supervised: a written contract is still not permission to execute.

---

## Touchpoints

- Created: the Phase 06 rows of `phase-blast-radius-registry.md`, Stage 1 and Stage 2 (listed under Blast Radius above).
- Edited by transfer, own lines only: `sources.json` (Stage 1: the rows `curated-unlock-schedules`, `unlock-page-watch` (its `hosts` grow batch by batch), `xrpl-escrow`, `coingecko-supply`, and `defillama-emissions` as a rejection record; Stage 2: this phase's supply rows); Stage 2 only: `api/routers/pair_trading/__init__.py`, `api/scripts/seed_e2e_pair_trading.py`, `api/tests/pair_trading/no_verdict.py`, `test_no_verdict_contract.py`, `web/components/pair-trading/coin/CoinDetail.tsx`, `api/data/pair_trading/budget_shares.json` (borrow host rows only).
- Reviewed content owned by this phase: `api/data/pair_trading/unlock_schedules/<coin_id>.json`, added batch by batch with the owner's approval per entry.
- Read only: `api/data/pair_trading/sources.py`, `identity.py`, `identity.json`, `universe.py`, `bar_store.py` (`read_usd_bars`, `primary_series`), `budget.py`; `api/models/pair_trading/common.py`, `events.py`; `api/data/cache.py` helpers; `api/scripts/snapshot_liqtide.py`, `deploy/start-collector.ps1` (patterns); `web/lib/api/pair-trading/client.ts`, `format-value-state.ts`.
- External hosts (each only after its own approval): Stage 1 `api.coingecko.com` (Demo key), the XRPL server approved at S1-0.7 (candidate `xrplcluster.com`), and the project domains cited by approved curated entries (page watcher, approved batch by batch); curation research reads project pages by hand-paced agent reads, not by the daily job. Stage 2 `api.llama.fi` (exchange balances, own approval), each approved chain endpoint, `api.bybit.com`, `www.okx.com`, and any host approved for B-4 or B-5. `defillama-datasets.llama.fi` is not used.
- Local data created: `cache/pair_trading/supply/archive/**` (immutable, not in git, in the owner's backup; one folder per source: `curated-unlock-schedules`, `coingecko-supply`, `xrpl-escrow`, `unlock-page-watch`), `cache/pair_trading/supply/samples/**`.

---

## Public Contracts

- New: `GET /api/pair-trading/supply/unlocks?coin=`, `/supply/unlocks/revisions?coin=`, `/supply/evidence?coin=`, `/supply/coverage`; readers for Phase 07 `api/analytics/pair_trading/supply.py :: unlock_events(coin_ids, start, end) -> list[EventRecord]` (ids equal the ids in `/supply/unlocks`), `schedule_coverage() -> dict[coin_id, ScheduleCoverage]`, `unlocks(coin_id)`, `evidence(coin_id)`; the components under `web/components/pair-trading/supply/` for reuse on Pair and Timeline; the curated file format (`format` 1, decision 16) and its reader `unlock_schedules.py`; the review script `pair_trading_unlock_review.py`; the archive format under `cache/pair_trading/supply/archive/` (versioned by a `format` field in each run file; earlier days are never converted in place); the daily one-shot `pair_trading_archive_supply.py` with `--dry-run` and `--review`.
- One environment name, already in REF 14: `PAIR_TRADING_COINGECKO_DEMO_KEY` (owner 2026-11-17). No other environment name and no new URL selection parameter.
- Unchanged: every existing route, response and page; `common.py`, `events.py`, `selection.ts`; the bar store and the conversion rule (read, never re-implemented); the three views; `/pairs`; the three existing guard tests.
- Compatibility rule for Phases 07 and 09: models are extended only by adding fields; reader signatures are kept; Phase 09 fails each supply source in turn through the same status path.
- Contract points resolved 17-11-26 (REF 15): CR-06-1 (supply-input candidates, adapter path, identity, unit, time and permission rules; REF 6, 12.1), CR-05-1 (borrow host rows in `budget_shares.json`; REF 9). CR-06-2 (`unlock_annotations.json`) is withdrawn 18-11-26: flags live in the curated file (REF 12.3). Changed 18-11-26 with the owner's unlock-source choice: REF 6 unlock-source rows, REF 12.1 to 12.3. Requested from the contract owner 18-11-26: `kind_text` in the REF 13 closed list of source-text fields. New readers for later phases: none beyond those above; the flag basis is a model field.

---

## Verification Evidence

| Gate / Scenario | Strategy | Proves SPEC criterion |
|---|---|---|
| unlock-size-measures golden-value scenario: `test_unlock_measures.py` (one event with all inputs incl. a moving conversion rate, one with circulating supply missing, one with a missing conversion day; store round trip) + E2E values | Fully-Automated | AC-13 |
| `test_no_verdict_contract.py` with this phase's models and requests + vitest and E2E rendered-copy checks | Fully-Automated | AC-13 (no threshold or expected-move wording), AC-16 (reserved words), AC-19 (this phase) |
| unlock-kinds-and-coverage scenario: `test_unlock_kinds.py`, `test_unlock_flags.py` (each kind, "as published", treasury-transfer row, re-lock, each curation reason, continuous-emission coin as zero-events) + E2E | Fully-Automated | AC-14 (automated leg) |
| Curated entries approved per batch by the owner; real kinds, unclassified count and named lists per curation state recorded (S1-G, S2-I3) | Hybrid | AC-14 (live leg) |
| schedule-revision scenario: `test_unlock_revisions.py` (two dated copies differing in all four ways; reconstructed label) + E2E | Fully-Automated | AC-15 |
| supply-evidence-labels scenario: `test_supply_router.py`, `test_supply_evidence.py` (families named for what is measured, coverage lists, not-covered is not zero, exchanges never summed) + E2E | Fully-Automated | AC-16 (automated leg) |
| Owner-PC `pair_trading_probe_supply.py` and per-adapter `-m integration` pins; five family minimums recorded with coin names, or the BLOCKED record | Hybrid | AC-16 (live leg); REF 12.4 |
| `test_supply_archive.py`, `test_supply_archive_script.py` (first write wins, gap recorded, no rewrite, curated snapshot bytes exact) + two consecutive real days on the owner's PC | Fully-Automated plus owner-PC record | C-11, C-17; feeds AC-15 |
| `test_unlock_schedules.py`, `test_unlock_schedules_committed.py`, `test_unlock_review_script.py` (schema, approval hash, real folder valid) | Fully-Automated | P06-12; feeds AC-14, AC-15 |
| `test_supply_inputs_coingecko.py`, `test_onchain_xrpl_escrow.py`, `test_unlock_page_watch.py` and each family adapter's no-request and projection tests (no body on disk, robots, refusals, pacing) | Fully-Automated | C-12; AC-19 (third-party fields); P06-13, P06-14 |
| `test_unlock_events.py` (id parity, coverage shape) | Fully-Automated | feeds AC-17 and AC-9 (Phase 07) |
| `test_supply_evidence.py` failed and stale source cases + vitest | Fully-Automated | AC-20 (this phase's sources) |

Manual test for the owner after Stage 1 EVL: open the archive folder, see two dated folders for each source, open one approved coin's schedule file in each, and read the `--review` list. After Stage 2 EVL: open `/pair-trading` over Tailscale, open the drawer of a coin with an upcoming unlock and read the four measures with their dates and sources and the project link; open a coin with no schedule in the source and read its reason; open a staked coin and a coin held in a disclosed exchange wallet; read the revision list and the research note.

---

## Test Infra Improvement Notes

(none identified yet)

---

## Resume and Execution Handoff

- Selected plan file path: `process/features/pair-trading/active/pair-trading_16-11-26/phase-06-supply_PLAN_16-11-26.md`
- Last completed step: Stage 1 loop steps 1-3 (RESEARCH, INNOVATE, PLAN-SUPPLEMENT), 17-11-26, and the replan around the curated unlock source, 18-11-26; see "Stage 1 Research Findings" and "Stage 1 Replan"
- Validate-contract status: pending (needed once for Stage 1 and refreshed for Stage 2)
- Supporting context files loaded: the umbrella plan; `pair-trading-contracts_REF_16-11-26.md` and `phase-blast-radius-registry.md` (re-read after their 16-11-26 revisions); `phase-01-identity_PLAN_16-11-26.md`; the Phase 02 and Phase 07 plans for the interfaces they give and expect; the frozen SPEC. To load at RESEARCH: `process/context/all-context.md`, `architecture.md`, `operating-instructions.md`, `north-star.md`, `decisions.md`, `data-sources/all-data-sources.md`, `tests/all-tests.md`, and the upstream phase reports.
- Execute anchor: `process/features/pair-trading/active/pair-trading_16-11-26/phase-06-supply_PLAN_16-11-26.md`
- Supporting phase files: `process/features/pair-trading/active/pair-trading_16-11-26/pair-trading-contracts_REF_16-11-26.md`, `process/features/pair-trading/active/pair-trading_16-11-26/phase-blast-radius-registry.md`, `process/features/pair-trading/active/pair-trading_16-11-26/pair-trading-umbrella_PLAN_16-11-26.md`
- Open items a fresh agent must check first: which stage is current (umbrella Current Execution State); S1-0.7 (XRPL method page, server terms, Ripple's escrow-account page) and the owner's endpoint approval; whether the owner moved XRP into batch B01; the owner's confirmation that the Demo key is set; which curation batches are approved (the report's batch records and `pair_trading_unlock_review.py check`); for Stage 2, the `budget_shares.json` rows for the borrow hosts and the outcome recorded for B-4 and B-5; the REF 13 answer on `kind_text`.
- Next step: Main presents the owner items in "Stage 1 Replan"; then S1-0.7, S1-0.8 and S1-0.5 (test baseline), then PVL for Stage 1. Batch B01 research may start once the owner has seen the batch plan; it writes proposals only. Nothing is fetched by the daily job without approval (RIPER-5).

---

## Validate Contract

(placeholder — vc-validate-agent writes this section before EXECUTE)
