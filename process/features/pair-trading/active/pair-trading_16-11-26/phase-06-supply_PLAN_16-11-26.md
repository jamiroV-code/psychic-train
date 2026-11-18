---
name: plan:pair-trading-phase-06-supply
description: "Pair Trading - Phase 06: unlock and supply evidence (Stage 1 immutable daily archive; Stage 2 four size measures, kinds, revisions, five supply families, coin-drawer block)"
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
**Phase status:** ⏳ PLANNED (Stage 1 loop steps 1-3 done 17-11-26; emissions source cannot be approved on its published terms, see "Stage 1 Research Findings"; owner decision open)
**Report destination:** process/features/pair-trading/active/pair-trading_16-11-26/phase-06-supply_REPORT_16-11-26.md (flat in the program task folder; one file with a Stage 1 section and a Stage 2 section)
**SPEC (frozen):** process/general-plans/active/pair-trading_16-11-26/pair-trading_SPEC_16-11-26.md
**Contracts:** pair-trading-contracts_REF_16-11-26.md (sections 6, 8.3, 8.6, 9, 10, 11.4, 12, 13, 14). **Ownership:** phase-blast-radius-registry.md (Phase 06 rows, Stage 1 and Stage 2)

**TL;DR:** This phase has two stages. Stage 1 starts right after Phase 01: once a day your PC saves the unlock schedules exactly as published that day, and never rewrites a saved day, because yesterday's schedule cannot be fetched again. It shows nothing on the site yet. Stage 2 comes after Phase 02: each coin's detail drawer gains an "Unlocks and supply" block with the next unlocks under four separately named size measures (the two dollar ones through the dated quote-to-USD conversion, no peg), the unlock kinds kept apart, every schedule change with its date, and five families of other supply evidence from real approved sources. Two of those families (labelled-wallet transfers, buyback or burn) have no source yet; if research finds none, the phase is BLOCKED and comes to you, it is not passed as "unavailable". Each stage needs its own validation and your "ENTER EXECUTE MODE".

Quick links: [Purpose](#purpose) / [Entry Gate](#entry-gate) / [Checklist](#implementation-checklist) / [Acceptance Criteria](#acceptance-criteria) / [Exit Gate](#exit-gate) / [Verification Evidence](#verification-evidence) / [Handoff](#resume-and-execution-handoff)

---

## Purpose

The trader wants each upcoming unlock sized in context (US-7), an honest statement of what was and was not found about price behaviour before unlocks (US-8), and other supply evidence beyond unlocks (US-9). This phase delivers SPEC outcomes 23 to 29 and proves AC-13, AC-14, AC-15 and AC-16. It is split because of one fact from research (SPEC B3): published schedules are revised after the fact, only 49% of then-future unlocks in an archived 2024 copy exist today with the same date and amount. The daily archive (C-11) therefore starts as early as possible and waits for no chart work; the measures that need US-dollar prices and volumes, and the adapters that call exchange hosts, wait for Phase 02.

Where the result is shown: Stage 1 has no surface of its own beyond its source row in the section status panel (written through the Phase 01 status recorder; no file of the panel is edited). Stage 2's interim surface is one "Unlocks and supply" block in the coin detail drawer. Final placement on the Pair evidence panel and the Timeline belongs to Phase 07, which reuses this phase's components and readers. No page, no tab, no fourth view.

What this phase is not: no size threshold, no countdown to a price reaction, no colour or wording implying an expected move (SPEC outcome 28, C-19); no claim that an unlock, transfer, balance change or unstaking is a sale (C-18); no backfilled history the source does not provide; no wallet tracking for teams, investors or market makers (SPEC research candidate).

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
| The emissions index (372 entries) matched 44 of 74 eligible coins by CoinGecko id, 41 with at least one event, 30 with no entry; the detail name differs from the coin id and must be read from the index; BTC and SKY have entries with zero events | SPEC B2 | VERIFIED 15-11-26 |
| Schedules mix real vesting with recorded treasury transfers and re-locks (ARB, ZRO, ENA cases) | SPEC B3 | VERIFIED 15-11-26 |
| Disclosed exchange-wallet balances per token exist daily; staking totals from each chain's own endpoint for about 15 chains; margin borrow public on Bybit and OKX with no history | SPEC B8 | VERIFIED access 15-11-26; terms not read |
| The emissions files' exact field names (event list, release type, supply and price fields) | Not readable without a body request; the Pro documentation of the matching paid endpoint lists `token, sources, protocolId, name, circSupply, circSupply30d, totalLocked, maxSupply, gecko_id, events, nextEvent, unlocksPerDay, mcap` | [INFERENCE] that the dataset file has the same fields; pinned by the S1-0.4 dry run after approval |
| `cache/pair_trading/` is covered by the existing `api/data/cache/*` ignore rule | REF 2; `.gitignore:18` | VERIFIED 17-11-26 (`git check-ignore -v`); the path means `cache.CACHE_ROOT / "pair_trading"`, a repo-root `cache/` folder is NOT ignored |
| The emissions index is about 23.6 MB and changes during the day | HEAD 17-11-26 16:21 UTC | VERIFIED 17-11-26 |
| DefiLlama documents emissions only as Pro (paid) endpoints; its terms forbid programmatic access to any API other than its official public API | api-docs.defillama.com, defillama.com/terms | VERIFIED 17-11-26 (see Stage 1 Research Findings) |

### Design decisions fixed by this plan (technical defaults, not owner questions)

1. **Archive unit.** One folder per UTC fetch date under `cache/pair_trading/supply/archive/defillama-emissions/<YYYY-MM-DD>/`: `index.json` (projection), `schedules/<coin_id>.json` (projection, slug taken from that day's index), `universe.json` (the eligible list with ids and market-value positions and the snapshot date, read from the Phase 01 universe; no provider call), and `runs/<run-time>.json` (per file: `fetched_at`, HTTP `Last-Modified`, `ETag`, byte count, SHA-256 of the raw body, outcome per coin: `archived`, `absent-from-index`, `zero-events`, `fetch-failed`). `raw/` exists only if the approval scope has `retain_raw`.
2. **Immutability.** A member file is written once, to a temporary name and then moved into place, and is never opened for writing again. A rerun on the same date may add only members that are missing (a failed fetch earlier that day) and writes a new `runs/` file; it never replaces a member. A date folder from an earlier day is never written to. A test compares hashes before and after a second run.
3. **Gaps are facts.** A date with no folder is a missed day, returned by `supply_archive.gaps()`. Nothing is copied from a neighbouring day. A failed coin on a day is a per-coin gap for that day.
4. **Allow-list projection.** Only factual schedule fields named in the adapter are kept (ids, names as published, dates, token amounts, recipient category text, release type, supply figures the source states, the source's own data timestamps). Any other field is dropped before anything is written, including any vendor judgment.
5. **Event identity across snapshots.** Events are compared per coin and per recipient category, in this order, with exact comparison and no tolerance: same date and same tokens = unchanged; same date, different tokens = `resized`; same tokens, different date = `moved` (nearest unclaimed date); what remains in the earlier copy = `removed`; what remains in the later copy = `added`. An event that changed both date and amount is therefore recorded as one `removed` and one `added`; that is stated in the revision list, not guessed away. The rule is checked against real consecutive snapshots at Stage 2 Step 0 and may be refined only with that evidence.
6. **Kinds come from the source's own release type**, through a mapping table written at Stage 2 Step 0 after the real shape is pinned: `one-off`, `step-change`, `continuous-emission`. A release the table cannot classify is shown with kind text "as published" and counted in a visible "unclassified" line; it is not forced into a kind.
7. **Continuous emission** is one row per coin and recipient with tokens per year, never a list of daily events. The four measures apply to that yearly amount and are labelled "per year".
8. **Flags.** `treasury_transfer` and `relocked` are set only from a field of the source (`flag_basis = "source-field"`) or from a reviewed project statement (`flag_basis = "project-statement"`) in `api/data/pair_trading/unlock_annotations.json`, read by `api/data/pair_trading/unlock_annotations.py` (REF 12.3; CR-06-2 resolved 17-11-26). Each annotation links a primary source controlled by the project, matches exactly one archived event (coin, schedule source, verbatim recipient label, date or span, and tokens when given), never changes tokens, dates or archived files, and sets nothing until the owner has reviewed the file. An annotation matching no event or several events sets no flag and is listed as unmatched. With no basis both flags are `None`.
9. **The four measures** (all `Sourced`, never blended, never summed across coins):
   - `pct_circulating` = tokens / circulating supply, with the supply's source and date.
   - `pct_max_supply` = tokens / maximum supply, with source and date; labelled as the same thing as percent of fully diluted value.
   - `usd_value` = tokens x `close_usd` of the coin's daily bar on the stated price date (default: the last completed UTC day at computation time) from `read_usd_bars(coin_id, "1d", ...)` on `primary_series(coin_id, "1d")`; price, price date, price source and conversion source are shown.
   - `usd_vs_average_daily_volume` = `usd_value` / mean daily `volume_usd` over the 30 completed UTC days ending the day before the price date, on that same named venue. Every day must have a volume and its conversion bar; otherwise `unavailable-input` with the number of days missing. The window length is a default of this plan (the SPEC says only "a stated earlier period"); it is shown next to the figure.
   A missing input gives `unavailable-input` for that measure only; the others are still shown.
10. **Circulating and maximum supply inputs** (REF 12.1; CR-06-1 resolved 17-11-26). Two candidates, neither validated nor approved: A, the supply figures the emissions files state themselves, if the pinned shape has them (no second source; the fields stay in the emissions projection); B, CoinGecko coin market data requested by CoinGecko id list (row `coingecko-supply`, host `api.coingecko.com`, whose free limit is shared with the existing attention jobs). Step S1-0.2a reads both from documentation and terms and recommends one; the owner approves it. With B (or any other approved source except A), Stage 1 builds `api/data/pair_trading/supply_inputs_<source>.py` and archives its projection as the member `supply_inputs.json` in that source's own date folder, first write wins. Rows are keyed by CoinGecko id (accepting `alt_ids`), never by ticker; values are tokens; `max_supply` stated as none gives `missing`; `total_supply` is kept apart and never substituted; no price, market value or volume field is kept, so the dollar measures have one price path only (decision 9). `observed_at` is the source's own update time per coin; a measure uses the newest archived snapshot dated on or before its computation date and is `stale` beyond the source's threshold. One batched request per daily run, stopping at the first 429; not a venue host, so no budget ledger. Until a supply-input source is approved both percentage measures read `unavailable-input` naming the input, and Stage 2 cannot be VERIFIED without approved supply inputs archived for the coins with an upcoming unlock.
11. **Timeline size.** `unlock_events` sets `size` to the event's `pct_circulating` and `size_measure = "pct_circulating"`. When that measure is not `ok` its named state is passed on; no other measure is substituted.
12. **Coverage.** `schedule_coverage()` returns per coin `has-schedule`, `zero-events` or `no-schedule-in-source`, with `covered_from` and `covered_to` (the first and last date the latest archived schedule speaks for) and provenance, as pinned in REF 11.4. "No unlock schedule in the source" coins are listed by name.
13. **Supply families are sampled forward** by the same daily one-shot (extended in Stage 2), into `supply_store` as dated samples per coin, per family and, where it applies, per exchange or venue. A series before its first sample reads `not-collected-yet`; a coin outside a family's coverage list reads `not-covered`; nothing is summed across exchanges or venues. A family with no approved source has no adapter, no rows and no panel.
14. **Research note.** The dated note on pre-unlock price behaviour (SPEC outcome 28) is static text taken from SPEC Background B3 with its limits, dated, reviewed by the owner, rendered by a component in `supply/**`. It contains no threshold presented as a rule and passes the rendered-copy check.
15. **No new scheduled task in Stage 2.** The Stage 1 daily task runs the extended one-shot.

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
| S7 5+ files | Yes | Stage 1 about 12 files; Stage 2 about 50 |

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
| Index projection | Keep the id-to-slug map for every index entry (small) plus the allow-listed fields of the eligible coins' entries; drop the rest | Keep the whole index projected | 23.6 MB a day; only eligible coins are used; the full id map still shows when a new coin appears. |
| First-write-wins | Temporary file, then `os.link` to the final name; `FileExistsError` = refused | `os.replace` (cache helpers), check-then-rename | `os.replace` overwrites; check-then-rename races. |
| Supply inputs | Candidate B, one request a day, keyless, stop at first 429 | A | See S1-0.2a. |
| Shape pin | Key-tree dry run, hand-made fixtures | Committing a recorded response | Terms (no copy or republish); size. |
| Schedule time | Daily, owner's choice of time, `StartWhenAvailable` | At logon | The archive date is the UTC fetch date; one run a day is the contract. |

### Inner Loop Refresh Note (PLAN-SUPPLEMENT, 17-11-26)

Sections changed: Phase status line; Overview facts table (field names, ignore rule, index size, terms); this findings section; Step S1-0 boxes; Stage 1 loop steps 1-3; Resume handoff. Checklist steps S1-A to S1-D are unchanged in scope; their method details are fixed by D1-D9 and the Decision Summary (PVL to fold them into the Validate Contract). Open: S1-0.5 (test baseline at the PVL base) and the owner's answers below. No REF or registry edit here; REF issues are returned to Main.

### Owner approval request (draft for Main to present)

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

#### Owner decision request (draft for Main to present)

> **Phase 06 Stage 1: unlock schedules without DefiLlama.** No free API gives unlock schedules under terms that allow a daily automated copy: Tokenomist, CryptoRank, DropsTab and Messari charge for it (Tokenomist also forbids storing without written consent), CoinMarketCal has no token amounts, CoinMarketCap and CoinGecko have no unlock data, and DefiLlama's open-source adapter code has been taken off GitHub (the copies left have no licence). Choose:
>
> a. **Curated schedule file (recommended).** We write each coin's unlock schedule from the project's own documents, one link per event; you review it; the daily archive snapshots it, and every change is recorded with its date. Expected: a status for all coins, dated unlocks for about 40-50. Note: a "revision" will then mean a change we found on that date, not the source's own publication date. Is that acceptable for the revision history (AC-15)?
> b. **Also try Mobula's free key** (you sign up at admin.mobula.io; free plan, terms allow personal use and keeping data). Its keyless test server answered "API access is unavailable on the Free plan", so it may not work; one test call settles it.
> c. **Optional page watcher**: once a day, record only whether each cited project page changed (no copy kept), to prompt a review. Yes or no?
> d. Or keep the earlier options (ask DefiLlama for permission; pay for an API, which changes the free-only rule).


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

- Phase 01 is ✅ VERIFIED (source gate, status recorder, universe reader, `sources.json` with the `defillama-emissions` row `pending`).
- This plan's `## Validate Contract` is written by vc-validate-agent (PVL) and covers Stage 1. Today it is a placeholder, so EXECUTE is blocked.
- The owner said "ENTER EXECUTE MODE" for Phase 06 Stage 1.
- For the live steps (S1-D): the emissions source validated at Step S1-0 (documentation and terms read) and approved by the owner with scope `collect` and `retain`, and an explicit yes or no on `retain_raw`. `display` is not needed until Stage 2. Steps S1-A to S1-C run on fixtures and wait for no approval.
- For the supply-input snapshot (S1-A4 live use, S1-D2): the candidate chosen at Step S1-0.2a validated and approved with `collect` and `retain` (and its `retain_raw` answer). The schedule archive does not wait for this approval; if it is still missing when Stage 1 closes, the snapshot step stays open and becomes a Stage 2 entry condition.
- A work branch from the agreed base that does not disturb Phase 02's preparation; Stage 1 edits no shared entry file except its own `sources.json` rows (`defillama-emissions`, and `coingecko-supply` if candidate B is chosen; registry: the one allowed overlap). A saved test baseline for that base.

Stage 2:

- Phases 01 and 02 are ✅ VERIFIED and Stage 1 is accepted with the archive running daily. In the default order Phases 03, 04, 08 and 05 are also VERIFIED.
- The validate-contract is refreshed by vc-validate-agent for Stage 2 (a Stage 1 contract does not cover Stage 2).
- The owner said "ENTER EXECUTE MODE" for Phase 06 Stage 2.
- Source approvals, one per source, with `collect`, `retain`, `display`: the emissions source extended to `display`; per supply family the sources validated at Step S2-0. A family's adapter step does not start without its approval.
- An owner-approved row in `api/data/pair_trading/budget_shares.json` for each borrow venue host (`api.bybit.com`, `www.okx.com`) (REF 9; CR-05-1 resolved 17-11-26). A host that already has a row (from Phase 02, 04 or 05) is used at its approved share unless the owner approves a changed share; a host without a row gets one added by this phase while it holds the file, after Step S2-0.5 records its caller inventory and the owner approves the share. `budget.py` is never edited.
- Supply inputs (REF 12.1) archived daily from an approved source since Stage 1 (or from the day of a late approval) before Step S2-B's live check.
- A work branch from the agreed base with a saved test baseline (pytest, vitest, tsc, island build, the section's E2E specs, `pairs.spec.ts`).

---

## Blast Radius

Exact list: `phase-blast-radius-registry.md`, section "Phase 06". Summary:

- Stage 1, new: `api/data/pair_trading/unlocks_defillama.py`, `supply_archive.py`, and `supply_inputs_<source>.py` only if a supply-input source other than candidate A is approved; `api/scripts/pair_trading_archive_supply.py`; `deploy/pair-trading/start-pair-archive.ps1`, `register-archive-task.ps1`, `README-archive.md`; `api/tests/pair_trading/test_supply_archive*.py`, `test_unlocks_defillama.py`, `test_supply_inputs_<source>.py` (with its adapter), `fixtures/supply/archive/**`, `fixtures/supply/inputs/**`. Edited: the `defillama-emissions` row of `sources.json` and, if candidate B is chosen, the `coingecko-supply` row; nothing else.
- Stage 2, new: `api/data/pair_trading/supply_staking_<chain>.py`, `supply_exchange_balances.py`, `supply_borrow_<venue>.py`, `supply_transfers.py`, `supply_buyback.py` (each only with a validated, approved source), `supply_store.py`; `api/analytics/pair_trading/supply.py`, `unlock_measures.py`, `unlock_revisions.py`; `api/models/pair_trading/supply.py`; `api/routers/pair_trading/supply.py`; `api/scripts/pair_trading_seed/supply.py`, `pair_trading_probe_supply.py`; `api/tests/pair_trading/test_unlock*.py`, `test_supply*.py`, `fixtures/supply/**`; `web/components/pair-trading/supply/**`, `web/lib/api/pair-trading/supply.ts`, `web/lib/types/pair-trading/supply.ts`, `web/e2e/pair-trading-supply.spec.ts`, vitest.
- Stage 2, new as well: `api/data/pair_trading/unlock_annotations.json` and its reader `unlock_annotations.py` (REF 12.3), with `fixtures/supply/annotations/**`.
- Stage 2, edited by transfer, own lines only: `api/routers/pair_trading/__init__.py`, `api/scripts/seed_e2e_pair_trading.py`, `sources.json` (this phase's rows), `api/tests/pair_trading/no_verdict.py`, `test_no_verdict_contract.py`, `web/components/pair-trading/coin/CoinDetail.tsx` (one mount), `api/data/pair_trading/budget_shares.json` (one row per borrow host that has none). Stage 2 also extends this phase's own Stage 1 files (`pair_trading_archive_supply.py`, `README-archive.md`).
- Risk tier: RT4 in both stages (a scheduled process on the owner's PC, new external hosts, irreversible stored data), plus Playwright in Stage 2. No new dependency; no `.gitignore` edit; no change to `web/playwright.config.ts`.
- Not touched: everything in the registry's forbidden list; `common.py`, `events.py`, `selection.ts` (frozen); every Phase 02 file including `budget.py`, `bar_store.py` and `identity.json`; `web/app/pair-trading/layout.tsx`, the pages, `views.ts`, `SectionNav.tsx`; the perp lane and `cache/perp/**`; `deploy/README.md`, `deploy/register-tasks.ps1`.

---

## Implementation Checklist

Each step ends with its own test gate; fix inside the step before moving on. Names are from the contracts REF; do not rename.

### Stage 1 - daily archive

#### Step S1-0 - Research (RESEARCH loop step; present findings and STOP)

No data endpoint is called in this step.

- [x] S1-0.1 Re-read REF 6, 12.1, 14, the Phase 01 report and the built `sources.py` (`permits`, `record_status`), `universe.py` and `cache.py` helpers; record drift. (17-11-26: drift D1-D10 under "Stage 1 Research Findings".)
- [x] S1-0.2 Emissions source, read-only: documentation, terms of use (collect, keep, keep raw, show privately, redistribute), documented addresses of the index and per-slug files, update cadence, any rate limit. Fill the row's `docs_url`, `hosts`, `key_required`, `stale_after_seconds` proposal. Present the approval request with the `retain_raw` question. (17-11-26: documented only as paid Pro; terms clause 8.9 conflict; owner options and `retain_raw` = no recommended.)
- [x] S1-0.2a Supply inputs (REF 12.1), read-only: for candidate A, whether the emissions documentation states circulating and maximum supply and in which unit and time fields; for candidate B, the documented CoinGecko endpoint that returns circulating, maximum and total supply by id list, its paging limit, update-time field, key requirement, terms (collect, keep, keep raw, show privately, attribution) and the other callers of that host in this repo (attention jobs, the Phase 01 probe). Recommend one candidate with reasons; present its approval request. Nothing is requested from either data endpoint here. (17-11-26: B recommended.)
- [x] S1-0.3 Confirm with `git check-ignore` (read-only) that the archive path is ignored by the existing rule, and read `api/scripts/snapshot_liqtide.py` for the exit-code contract and `deploy/start-collector.ps1` for the launcher pattern. (17-11-26: ignored by `.gitignore:18`; D7-D9.)
- [x] S1-0.4 Decide how the real file shape is pinned without committing third-party data: after approval, the owner runs the adapter once in dry-run mode; the worker reads the field names from that output and writes the allow-list and a hand-made fixture with the real field names and invented, clearly marked test values. (17-11-26: key-tree dry run, see S1-0.4 method.)
- [ ] S1-0.5 Record the test baseline. Present findings to the owner. PAUSE.

#### Step S1-A - Adapter

- [ ] S1-A1. `api/data/pair_trading/unlocks_defillama.py`: `fetch_index()`, `fetch_schedule(slug)`, `project_index(raw)`, `project_schedule(raw)`, `slug_for(coin_id, alt_ids, index)`. `sources.permits("defillama-emissions", "collect")` before a client exists; without approval it returns `source-not-approved` and makes no request. The slug is read from that day's index by CoinGecko id (accepting `alt_ids` from the identity registry), never built from a name. Returns the raw bytes' SHA-256, byte count, `Last-Modified` and `ETag` with each projection.
- [ ] S1-A2. `test_unlocks_defillama.py`: no client is constructed for a `pending` source; a coin whose slug differs from its id is found through the index; a coin absent from the index is `absent-from-index`, not an error; an entry with zero events is `zero-events`; a fixture carrying a field outside the allow-list (a vendor judgment) proves the field is absent from the projection; a malformed body is a recorded failure; an opt-in `-m integration` shape pin.
- [ ] S1-A3. Run the touched test file - green.
- [ ] S1-A4. Only if a supply-input source other than candidate A is chosen: `api/data/pair_trading/supply_inputs_<source>.py`: `fetch_supply(coin_ids)` (one batched request per page), `project_supply(raw)` with the REF 12.1 allow-list (`coin_id`, `circulating_supply`, `max_supply`, `total_supply`, `observed_at`, all in tokens; nothing else). `sources.permits(source_id, "collect")` before a client exists; stops at the first 429. With candidate A instead, the emissions allow-list of S1-A1 keeps the stated supply fields with their unit and time fields, and S1-A2's fixture covers them.
- [ ] S1-A5. `test_supply_inputs_<source>.py` (only with S1-A4): no client for a `pending` source; ids not tickers (a same-ticker different-id fixture row is ignored); `max_supply` stated as none stays `None`, not 0 and not total supply; a price or market-value field in the fixture is absent after projection; a 429 stops the run and is recorded; opt-in `-m integration` shape pin. Run - green.

#### Step S1-B - Immutable archive store

- [ ] S1-B1. `api/data/pair_trading/supply_archive.py`: `write_member(source_id, date, member, payload, meta)` (refuses when the member exists; temporary name then move), `write_run(source_id, date, run)`, `read_day(source_id, date)`, `dates(source_id)`, `gaps(source_id)`, `latest(source_id)`, `first_date(source_id)`. Writing to any date other than the current UTC date is refused. The store keeps fetch time, HTTP modification time and the source's own data timestamps as separate fields.
- [ ] S1-B2. `test_supply_archive.py` with a module-level autouse fixture depending on `isolated_cache`: write then read back across the file boundary; a second write of the same member is refused and the bytes on disk are unchanged (hash compared); a same-day rerun adds only a missing member; a write to yesterday's folder is refused; a skipped date appears in `gaps()`; an interrupted write leaves no partial member; the raw body is absent unless `retain_raw` is in scope.
- [ ] S1-B3. Run the touched test file - green; verify isolation with the `--setup-show` count check (all-tests.md rule 10).

#### Step S1-C - Daily one-shot

- [ ] S1-C1. `api/scripts/pair_trading_archive_supply.py`: one run = load the eligible list from the Phase 01 universe, write `universe.json`, fetch and project the index, then each eligible coin's schedule; then, if a supply-input adapter exists and its source is approved, one supply snapshot written as `supply_inputs.json` in that source's date folder; write members and the run file; record each source's status through `sources.record_status`. One coin or one source failing never stops the others. Modes: default, `--dry-run` (prints the projection's field names, writes nothing). Exit codes per the existing one-shot precedent.
- [ ] S1-C2. `test_supply_archive_script.py` (injected fetch and clock): a full run writes every member once; a run with two failing coins records them and exits with the partial-failure code; a rerun the same day fills only those two; a run on the next day starts a new folder and leaves the first untouched; with the source `pending` nothing is fetched and nothing is written; with the supply-input source `pending` the schedule archive still runs and no supply member is written; a failed supply snapshot leaves the schedule members intact.
- [ ] S1-C3. Run the touched test files - green.

#### Step S1-D - Owner-PC start

- [ ] S1-D1. `deploy/pair-trading/start-pair-archive.ps1`, `register-archive-task.ps1` (daily; run by the owner, never by a worker), `README-archive.md` (what it calls, where the archive lives, that it is not in git and must be included in the owner's backup, how to read `gaps()`).
- [ ] S1-D2. Approval recorded in the `defillama-emissions` row (and in the supply-input row when that source is approved). Owner runs the dry run (S1-0.4); the allow-lists and the fixtures are finalised from the real field names; S1-A and S1-B tests re-run green.
- [ ] S1-D3. Owner runs the first real snapshot. Recorded: date, coins archived, coins absent from the index (compared with the 30 named in SPEC B2, differences listed), zero-event entries, failures, total bytes; supply inputs archived (coins covered, coins with no maximum supply, newest and oldest `observed_at`) or the open approval.
- [ ] S1-D4. HARD STOP: the owner registers the daily task. After the next day's scheduled run: two consecutive date folders exist, the first one's hashes are unchanged, `gaps()` is empty.
- [ ] S1-D5. Stage 1 gates once (Exit Gate, Stage 1), independent EVL, report section written, umbrella state updated through UPDATE PROCESS. Stage 1 accepted.

### Stage 2 - measures, kinds, revisions, supply families, drawer block

#### Step S2-0 - Research (RESEARCH loop step; present findings and STOP)

No data endpoint of an unapproved source is called.

- [ ] S2-0.1 Re-read REF 8.3, 8.6, 9 (share file rule), 11.4, 12 (12.1 supply inputs, 12.3 flags), 13, the Phase 02 report and the built `bar_store.py`, `budget.py`, `budget_shares.json`, `CoinDetail.tsx`, seeder runner and gate lists; record drift.
- [ ] S2-0.2 From the real archive (local files, no network): the release-type values present and the kind mapping table (design decision 6); which supply and price fields the source states; the event-identity rule run over the real consecutive snapshots collected so far, with every `moved`, `resized`, `added`, `removed` it produces listed for a hand check; coverage counts against SPEC B2.
- [ ] S2-0.3 Supply inputs, from the real archive (no network): coverage of circulating and maximum supply for the coins with an upcoming unlock, the `observed_at` ages, the units, and any coin whose schedule tokens and supply refer to different units (a redenomination without a ratio). If no supply-input source was approved during Stage 1, repeat the approval request here.
- [ ] S2-0.4 Staking: for the eligible coins on chains with their own stake, each chain's own documented public endpoint, what it reports (staked amount, total supply basis, unstaking queue or not), terms, limits. Propose the chains to ask approval for; at least two endpoints are needed for the minimum.
- [ ] S2-0.5 Exchange-disclosed balances: the documented `protocol/{exchange}` shape, which exchanges disclose which universe coins, terms; propose the exchanges. Borrow: Bybit and OKX documented margin endpoints, fields (rate, availability), weights, terms; undocumented endpoints stay out. For each borrow host without a `budget_shares.json` row: caller inventory (the P-PT-INV columns) and a proposed share with the arithmetic, for the owner's approval.
- [ ] S2-0.6 B-4 and B-5 search as described above; one recorded outcome per family.
- [ ] S2-0.7 Review the proposed minimums of REF 12.4 against what was found; a better-evidenced number is proposed through the contract owner, not written here.
- [ ] S2-0.8 Sampling cadence per family (default daily, in the archive one-shot) and staleness threshold per family, declared next to each adapter.
- [ ] S2-0.9 Record the test baseline. Present findings, the approval requests and, if it applies, the below-minimum question to the owner. PAUSE.

#### Step S2-A - Models

- [ ] S2-A1. `api/models/pair_trading/supply.py`: `UnlockEvent` (`id`, `coin_id`, `kind`, `date`, `date_precision`, `end`, `tokens`, `recipient_label` marked `source_text`, `schedule_published_on`, `reconstructed_from: str | None`, `treasury_transfer: bool | None`, `relocked: bool | None`, `flag_basis`, and the four `Sourced` measures `pct_circulating`, `pct_max_supply`, `usd_value`, `usd_vs_average_daily_volume` with their input facts: supply date, price, price date, venue, window start, window end, days used); `EmissionRate` (yearly tokens and the same four measures); `UnlockRevision` (`change`, `first_seen_on`, `earlier`, `later`); `ScheduleCoverage` exactly as REF 11.4; `SupplyFamilyBlock` (`family`, `measured` text key, `rows[]` each `Sourced` with the exchange or venue named, `method_text` marked `source_text` where the family has one, `covered_coins[]`); the four response models, each with `sources` and `generated_at`. No field for a threshold, a countdown or an expected move.
- [ ] S2-A2. `test_supply_models.py`: validators (a measure that is `ok` carries its input facts; flags are `None` unless `flag_basis` is given; a family row never has a cross-exchange total). Run - green.

#### Step S2-B - Four size measures

- [ ] S2-B1. `api/analytics/pair_trading/unlock_measures.py`: pure functions `pct_circulating`, `pct_max_supply`, `usd_value`, `usd_vs_average_daily_volume` per design decision 9, taking their inputs as arguments; one composing function that reads the archive, the newest archived supply-input snapshot dated on or before the computation date (REF 12.1) and `read_usd_bars`.
- [ ] S2-B2. `test_unlock_measures.py`, hand-computed golden values. Worked case: 10,000,000 tokens; circulating 400,000,000 gives 2.5%; maximum 1,000,000,000 gives 1.0%; a USDT-quoted daily close of 2.00 with a USDT/USD close of 0.999 gives a price of 1.998 US dollars and a value of 19,980,000 US dollars (20,000,000 would be the peg error and the test asserts it is not returned); a three-day fixture window with quote volumes 50,000,000, 60,000,000 and 70,000,000 and conversion closes 1.000, 0.999 and 1.001 gives 50,000,000, 59,940,000 and 70,070,000 US dollars, mean 60,003,333.33, ratio 0.33298. Further cases: circulating supply missing gives `unavailable-input` for that measure while the other three are unchanged; one conversion bar missing in the window gives `unavailable-input` with "1 day missing" and no shortened window; a missing price-date conversion bar gives `unavailable-input` for both dollar measures; a USD-quoted coin uses factor 1 with no conversion source; a USDC-quoted coin uses its own conversion series; a coin with no verified market gives `unavailable-input` for both dollar measures and the two supply measures still show.
- [ ] S2-B2a. Supply-input cases (REF 12.1): a snapshot dated after the computation date is never used; a snapshot older than the source's threshold gives `stale` with its date; `max_supply` stated as none gives `pct_max_supply` = `missing` with the reason while `pct_circulating` is unchanged; `total_supply` is never used; a coin with a redenomination that has no ratio gives `unavailable-input`; an unapproved supply-input source gives `unavailable-input` naming it.
- [ ] S2-B3. One test writes bars and conversion bars through the Phase 02 store writers and reads the measure back (store round trip). Run the touched test files - green.

#### Step S2-C - Kinds, coverage, flags

- [ ] S2-C1. In `api/analytics/pair_trading/supply.py`: `unlocks(coin_id)` building events and emission rates from the latest archived schedule with the kind mapping; `schedule_coverage()`; `unlock_events(coin_ids, start, end) -> list[EventRecord]` (ids equal the ids in `/supply/unlocks`, `kind="unlock"`, month-only source dates as a span with `date_precision="month"`, size per design decision 11, `revision` filled from Step S2-D).
- [ ] S2-C2. `test_unlock_kinds.py` on a fixture schedule with each kind: a one-off release is one dated event; a step change in a gradual release is one dated event of its own kind; continuous emission is one yearly-rate row and produces no event and no `EventRecord`; a treasury-transfer row and a re-lock carry their flag with its basis; an unclassifiable release is shown "as published" and counted; a coin absent from the source reads "no unlock schedule in the source" and is in the named list; a zero-event entry is its own condition.
- [ ] S2-C3. `test_unlock_events.py`: id parity with `/supply/unlocks`; range filtering; `schedule_coverage()` states and covered dates; a month-precision event has an `end`.
- [ ] S2-C4. Project-statement flags (REF 12.3): `unlock_annotations.json` (status `proposed` until the owner's review) and `unlock_annotations.py :: load_annotations(path=None)`; flag functions take the annotations as a parameter. First rows: the SPEC B3 cases (ARB, ZRO, ENA) only where research finds the project's own primary statement, each with its link, publication date and check date; a case without one gets no row. `test_unlock_annotations.py`: an exact match sets the flag with basis `project-statement`; a near match (other date, other label, other amount) sets nothing; one annotation matching two events sets nothing and is listed as unmatched; a `proposed` file sets no flag; tokens and dates of the event are unchanged.
- [ ] S2-C5. Run the touched test files - green.

#### Step S2-D - Revisions

- [ ] S2-D1. `api/analytics/pair_trading/unlock_revisions.py`: `diff(earlier_day, later_day) -> list[UnlockRevision]` per design decision 5; `revisions(coin_id)` over all consecutive archived days (a gap day is skipped and the revision's `first_seen_on` is the later day, with the gap noted); `reconstructed_from(coin_id)` = the first archive date, attached to every event dated before it.
- [ ] S2-D2. `test_unlock_revisions.py`: two dated copies that differ in all four ways give exactly one `moved`, one `resized`, one `added`, one `removed`, each with the date first seen and the earlier value kept; an event changed in both date and amount is a `removed` plus an `added`; identical copies give nothing; a missed day between copies is stated; events before the first snapshot carry the reconstructed label with that date; the latest values and the earlier values are both present in the response.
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
- [ ] S2-F4. Gate lists: this phase's models, seeded requests and the fields `recipient_label` and `method_text`. `test_no_verdict_contract.py`: green with a listed word inside `method_text`; red when "selling", "buying", "dumping" or "accumulation" is planted in a family's `measured` key, a reason or an enum.
- [ ] S2-F5. Run the touched test files and the three existing guards - green, existing guard files unmodified.

#### Step S2-G - Web: components and the drawer block

- [ ] S2-G1. `web/lib/types/pair-trading/supply.ts`, `web/lib/api/pair-trading/supply.ts`.
- [ ] S2-G2. `web/components/pair-trading/supply/**`: unlock table (date, tokens, recipient label as source text, kind in words, schedule date, the four measures each under its own name with source and date, flags with their basis, the reconstructed label); emission-rate rows labelled "per year"; revision list (change, date first seen, earlier and later value); supply evidence table per family, named for what is measured, exchanges and venues in separate rows; coverage list; the dated research note. Each missing value shows its state phrase. No size-based colour, no countdown, no wording about an expected move.
- [ ] S2-G3. `web/components/pair-trading/coin/CoinDetail.tsx`: one mount of the "Unlocks and supply" block. No other shared web file is edited.
- [ ] S2-G4. Vitest: each kind; each measure `ok` and `unavailable-input`; "no unlock schedule in the source"; zero-event entry; each revision kind; `not-covered`, `not-collected-yet`, source unavailable since; API error keeps the last data with a dated note; rendered-copy check (the four reserved words and the gate list absent outside `data-source-text` elements). Mutation-check each distinct render branch once.
- [ ] S2-G5. Run `pnpm --filter web test` for the touched files and `pnpm --filter web exec tsc --noEmit --incremental false` - green.

#### Step S2-H - Seeder and E2E

- [ ] S2-H1. `api/scripts/pair_trading_seed/supply.py`: writes two archive days (through the real archive writer with an injected date), supply samples, and relies on the Phase 02 seed for bars and conversion bars; runs the real analytics; `check()` fails with the missing states unless all are present: an event with all four measures on a USDT coin, one with circulating supply missing, one with a missing conversion day, each kind, a treasury-transfer row, a re-lock, all four revision kinds, a reconstructed event, a coin absent from the source, a zero-event coin, each built family with a covered and a not-covered coin, two exchanges with different balances. One explicit call in `seed_e2e_pair_trading.py`.
- [ ] S2-H2. `web/e2e/pair-trading-supply.spec.ts`: open a coin's drawer from `/pair-trading`; the four measures show the manifest's values under their names; the missing-input measure reads "unavailable" while its neighbours show numbers; kinds are told apart; the revision list shows the earlier and the later value with the date; "no unlock schedule in the source" for the absent coin; families show exchanges separately; a not-covered coin reads not covered; the research note is present with its date; no navigation link was added and the views are unchanged; visible text outside source-text elements contains no listed word.
- [ ] S2-H3. `test_seed_supply.py`: `check()` is proven to fail when a designed state is removed.
- [ ] S2-H4. Run the seeder test and `cd web && SCREENER_REFRESH_WORKER=0 pnpm test:e2e -- pair-trading-supply` - green.

#### Step S2-I - Owner-PC probes and family minimums

- [ ] S2-I1. `api/scripts/pair_trading_probe_supply.py` (owner-PC, refuses any unapproved source, respects the budget): one real call per approved source, shape compared with the adapter's allow-list, differences reported; writes a dated report under the cache root.
- [ ] S2-I2. Owner runs the probe and one full run of the extended one-shot. Recorded per family with coin names against REF 12.4: staking (3 universe coins from 2 chain endpoints, queue where exposed); exchange balances (2 exchanges, 3 universe coins each); borrow (1 venue, 5 universe coins); transfers and buyback or burn (1 approved source, 1 universe coin each, method text verbatim), or the BLOCKED record from Step S2-0.6.
- [ ] S2-I3. Real unlock evidence recorded: the four measures for at least one real upcoming unlock of a universe coin, with every input's source and date and the conversion bar used; the kinds present in the real archive; the real revision records produced since Stage 1 began (a count of zero is a valid, stated result); the named list of coins with no schedule in the source.
- [ ] S2-I4. Any family below its minimum: phase 🚧 BLOCKED, question to the owner as set out under "B-4 and B-5". No workaround is built.

#### Step S2-J - Close

- [ ] S2-J1. Full gates once (Exit Gate, Stage 2).
- [ ] S2-J2. Proposed text for `deploy/README.md` and `process/context/data-sources/all-data-sources.md` handed to the Master Planner in the report; those files are not edited here.

---

## Acceptance Criteria

| ID | Criterion | Proven by |
|---|---|---|
| P06-1 (C-11, REF 12.1) | Schedules are archived daily as published; a saved day is never rewritten; a missed day is a recorded gap; nothing archived is tracked by git | `test_supply_archive.py`, `test_supply_archive_script.py`; owner-PC record S1-D3, S1-D4; `git status` check |
| P06-2 (C-12) | No request to an unapproved source; vendor fields outside the allow-list never reach disk | `test_unlocks_defillama.py`; each family adapter's test |
| P06-3 (AC-13) | Each unlock shows four separately named measures that match hand-computed values; the dollar ones use the dated conversion with no peg; a measure with a missing input reads "unavailable" and the others still show; no threshold, countdown or expected-move wording or colour | `test_unlock_measures.py`; `test_no_verdict_contract.py`; vitest and E2E |
| P06-4 (AC-14) | One-off releases, step changes and continuous emission are different kinds, emission as a yearly rate and not as events; treasury transfers and re-locks are labelled where the source or project states them; a coin without a schedule reads "no unlock schedule in the source" and is listed by name | `test_unlock_kinds.py`; E2E; owner-PC probe of the current schedule shape (Hybrid) |
| P06-5 (AC-15) | A moved, resized, added or removed unlock is shown with the date the change was first seen and the earlier value kept; history before collection began is labelled as reconstructed with the schedule's date | `test_unlock_revisions.py`; E2E |
| P06-6 (AC-16) | Staking share and queue, disclosed exchange-wallet balances per exchange, labelled-wallet transfers, borrow figures and buyback or burn amounts are each named for what is measured, show which coins they cover, never use the four reserved words, and a coin outside coverage reads not covered, not zero | `test_supply_router.py`, `test_supply_evidence.py`; `test_no_verdict_contract.py`; E2E; owner-PC shape pins (Hybrid) |
| P06-7 (REF 12.4) | Every one of the five families has real data from an approved source at its minimum on the owner's PC; otherwise the phase is BLOCKED and with the owner | Step S2-I2 record or the BLOCKED record |
| P06-8 (REF 11.4) | `unlock_events` ids equal the ids in `/supply/unlocks`; `schedule_coverage()` returns the pinned shape | `test_unlock_events.py` |
| P06-9 (AC-20, own sources) | A failed or stale supply source leaves the block open with that family marked and the last sample dated; other families unaffected | `test_supply_evidence.py`; vitest |
| P06-10 (surface) | The result is one block in the coin drawer; no page, tab or navigation link is added | E2E absence assertion |
| P06-11 (SPEC outcome 28) | The research note is shown with its date and limits and states no rule | vitest; E2E |

---

## Exit Gate

Stage 1, run once after the last Stage 1 edit, from the repo root (RT4):

```bash
uv run --project api pytest api/tests/pair_trading/test_supply_archive.py api/tests/pair_trading/test_supply_archive_script.py api/tests/pair_trading/test_unlocks_defillama.py -q
# Expected: all passed. If a supply-input adapter was built (S1-A4), append api/tests/pair_trading/test_supply_inputs_<source>.py to this command.

UV_FROZEN=1 uv run --project api pytest api/ -q
# Expected: no failure beyond the saved baseline

git check-ignore -q api/data/cache/pair_trading/supply/archive/defillama-emissions/probe && echo ignored
# Expected: ignored

git status --porcelain api/data/cache
# Expected: empty

git diff --stat <base>..HEAD -- api/main.py api/routers web .github .gitignore deploy/README.md deploy/register-tasks.ps1
# Expected: empty (Stage 1 touches no router, no web file, no shared deploy file)
```

- Steps S1-A to S1-D checked; two consecutive real daily snapshots on the owner's PC with unchanged hashes; the task registered by the owner.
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
- Regression: the section's earlier E2E specs and `/pairs` pass unchanged.
- Independent tester re-ran the gates; the owner read the drawer block for three coins of his choice and confirmed (User Confirmation).
- Stage 2 section of the report written.

What green proves: AC-13 to AC-16 and this phase's part of AC-19 and AC-20; an archive that keeps each day as published; real figures from approved sources. What it does not prove: that a published schedule is right (a fresh file is not proof); anything about price behaviour around unlocks; revisions that happened before the archive began; coverage of coins the sources do not list.

---

## Blockers That Would Justify BLOCKED Status

- Phase 01 not VERIFIED (Stage 1) or Phase 02 not VERIFIED (Stage 2); the validate-contract a placeholder or not refreshed for the stage; no "ENTER EXECUTE MODE" for the stage.
- The emissions source not approved, or its terms do not allow keeping the data: no archive can start. This goes to the owner at once, because every day without the archive is history that cannot be recovered.
- A supply family below its real-data minimum, including B-4 or B-5 ending with no validated, approved source: BLOCKED and with the owner; never passed as "unavailable".
- No validated, approved supply-input source (REF 12.1), or none archived for the coins with an upcoming unlock: `pct_circulating` and `pct_max_supply` have no real data, so AC-13 cannot be proven on the owner's PC.
- No conversion source for a quote in use (Phase 02's P-PT-FX): the two dollar measures read "conversion unavailable" for those coins; if that covers every coin with an upcoming unlock, AC-13's real-data leg is blocked.
- No owner-approved `budget_shares.json` row for a borrow venue host: the borrow family cannot collect from that venue.
- The real schedule shape gives no usable release type, so kinds cannot be told apart without guessing.
- A needed edit falls outside the Phase 06 registry rows.
- An archived day would have to be rewritten to fix a format mistake: stop and ask; the earlier days stay as they are and the format change is versioned forward.

---

## Phase Loop Progress

Orchestrator reads this before deciding which subagent to spawn next. The canonical 7-step inner loop
`R → I → P → PVL → E → EVL → UP` SKIPS SPEC (SPEC ran once in the outer program loop). This phase runs
the loop twice, once per stage; the Stage 1 list must be complete before the Stage 2 list starts.

Stage 1 (archive):

- [x] 1. RESEARCH — research-agent: Step S1-0 done; Phase 01 report read; test context loaded; plan drift checked; approval request shown to the owner (17-11-26: S1-0.1..S1-0.4 done; approval request drafted for Main to present; S1-0.5 test baseline still open)
- [x] 2. INNOVATE — innovate-agent: archive layout and shape-pin method confirmed against the contracts REF; Decision Summary written (17-11-26)
- [x] 3. PLAN-SUPPLEMENT — plan-agent: this plan updated with research gaps; Inner Loop Refresh Note if sections changed (or "n/a — research clean") (17-11-26)
- [ ] 4. PVL — vc-validate-agent: full V1-V7 for Stage 1; validate-contract written per `.claude/skills/vc-validate-findings/references/example-validate-output.md` (Status / Gate / Plan updates applied / Execute-agent instructions / Test gates / High-risk pack / Backlog artifacts / Known gaps / Accepted by); then STOP for the owner
- [ ] 5. EXECUTE — only after the owner's "ENTER EXECUTE MODE" for Phase 06 Stage 1; Stage 1 checklist done; per-step test gates green
- [ ] 6. EVL — independent tester: Stage 1 gates green; EVL HANDOFF SUMMARY written
- [ ] 7. UPDATE PROCESS — Stage 1 report section written, umbrella state updated ("Stage 1 accepted"), commit done; then STOP for the owner

Stage 2 (evidence):

- [ ] 1. RESEARCH — research-agent: Step S2-0 done; Phase 02 report and the real archive read; contract answers read; approval requests and any below-minimum question shown to the owner
- [ ] 2. INNOVATE — innovate-agent: kind mapping, event-identity rule, sampling cadence confirmed; Decision Summary written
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
- Edited by transfer, own lines only: `sources.json` (Stage 1: the `defillama-emissions` row and, if chosen, the `coingecko-supply` row; Stage 2: this phase's supply rows); Stage 2 only: `api/routers/pair_trading/__init__.py`, `api/scripts/seed_e2e_pair_trading.py`, `api/tests/pair_trading/no_verdict.py`, `test_no_verdict_contract.py`, `web/components/pair-trading/coin/CoinDetail.tsx`, `api/data/pair_trading/budget_shares.json` (borrow host rows only).
- Read only: `api/data/pair_trading/sources.py`, `identity.py`, `universe.py`, `bar_store.py` (`read_usd_bars`, `primary_series`), `budget.py`; `api/models/pair_trading/common.py`, `events.py`; `api/data/cache.py` helpers; `api/scripts/snapshot_liqtide.py`, `deploy/start-collector.ps1` (patterns); `web/lib/api/pair-trading/client.ts`, `format-value-state.ts`.
- External hosts (each only after its own approval): `defillama-datasets.llama.fi` (Stage 1), `api.coingecko.com` (Stage 1, only if supply-input candidate B is chosen); `api.llama.fi`, each approved chain endpoint, `api.bybit.com`, `www.okx.com`, and any host approved for B-4 or B-5 (Stage 2).
- Local data created: `cache/pair_trading/supply/archive/**` (immutable, not in git, in the owner's backup), `cache/pair_trading/supply/samples/**`.

---

## Public Contracts

- New: `GET /api/pair-trading/supply/unlocks?coin=`, `/supply/unlocks/revisions?coin=`, `/supply/evidence?coin=`, `/supply/coverage`; readers for Phase 07 `api/analytics/pair_trading/supply.py :: unlock_events(coin_ids, start, end) -> list[EventRecord]` (ids equal the ids in `/supply/unlocks`), `schedule_coverage() -> dict[coin_id, ScheduleCoverage]`, `unlocks(coin_id)`, `evidence(coin_id)`; the components under `web/components/pair-trading/supply/` for reuse on Pair and Timeline; the archive format under `cache/pair_trading/supply/archive/` (versioned by a `format` field in each run file; earlier days are never converted in place); the daily one-shot `pair_trading_archive_supply.py`.
- No new environment name and no new URL selection parameter.
- Unchanged: every existing route, response and page; `common.py`, `events.py`, `selection.ts`; the bar store and the conversion rule (read, never re-implemented); the three views; `/pairs`; the three existing guard tests.
- Compatibility rule for Phases 07 and 09: models are extended only by adding fields; reader signatures are kept; Phase 09 fails each supply source in turn through the same status path.
- Contract points resolved 17-11-26 (REF 15): CR-06-1 (supply-input candidates, adapter path, identity, unit, time and permission rules; REF 6, 12.1), CR-06-2 (`unlock_annotations.json` and its reader; REF 12.3), CR-05-1 (borrow host rows in `budget_shares.json`; REF 9). New readers for later phases: none beyond those above; the flag basis is a model field.

---

## Verification Evidence

| Gate / Scenario | Strategy | Proves SPEC criterion |
|---|---|---|
| unlock-size-measures golden-value scenario: `test_unlock_measures.py` (one event with all inputs incl. a moving conversion rate, one with circulating supply missing, one with a missing conversion day; store round trip) + E2E values | Fully-Automated | AC-13 |
| `test_no_verdict_contract.py` with this phase's models and requests + vitest and E2E rendered-copy checks | Fully-Automated | AC-13 (no threshold or expected-move wording), AC-16 (reserved words), AC-19 (this phase) |
| unlock-kinds-and-coverage scenario: `test_unlock_kinds.py` (each kind, treasury-transfer row, re-lock, coin absent from the source, zero-event entry) + E2E | Fully-Automated | AC-14 (automated leg) |
| Owner-PC dry run and `-m integration` pin of the current schedule shape; real kinds and the named no-schedule list recorded (S1-D2, S2-I3) | Hybrid | AC-14 (live leg) |
| schedule-revision scenario: `test_unlock_revisions.py` (two dated copies differing in all four ways; reconstructed label) + E2E | Fully-Automated | AC-15 |
| supply-evidence-labels scenario: `test_supply_router.py`, `test_supply_evidence.py` (families named for what is measured, coverage lists, not-covered is not zero, exchanges never summed) + E2E | Fully-Automated | AC-16 (automated leg) |
| Owner-PC `pair_trading_probe_supply.py` and per-adapter `-m integration` pins; five family minimums recorded with coin names, or the BLOCKED record | Hybrid | AC-16 (live leg); REF 12.4 |
| `test_supply_archive.py`, `test_supply_archive_script.py` (first write wins, gap recorded, no rewrite) + two consecutive real days on the owner's PC | Fully-Automated plus owner-PC record | C-11, C-17; feeds AC-15 |
| `test_unlocks_defillama.py` and each adapter's no-request and projection tests | Fully-Automated | C-12; AC-19 (third-party fields) |
| `test_unlock_events.py` (id parity, coverage shape) | Fully-Automated | feeds AC-17 and AC-9 (Phase 07) |
| `test_supply_evidence.py` failed and stale source cases + vitest | Fully-Automated | AC-20 (this phase's sources) |

Manual test for the owner after Stage 1 EVL: open the archive folder, see two dated folders, open one coin's schedule file in each. After Stage 2 EVL: open `/pair-trading` over Tailscale, open the drawer of a coin with an upcoming unlock and read the four measures with their dates and sources; open a coin with no schedule in the source; open a staked coin and a coin held in a disclosed exchange wallet; read the revision list and the research note.

---

## Test Infra Improvement Notes

(none identified yet)

---

## Resume and Execution Handoff

- Selected plan file path: `process/features/pair-trading/active/pair-trading_16-11-26/phase-06-supply_PLAN_16-11-26.md`
- Last completed step: Stage 1 loop steps 1-3 (RESEARCH, INNOVATE, PLAN-SUPPLEMENT), 17-11-26; see "Stage 1 Research Findings"
- Validate-contract status: pending (needed once for Stage 1 and refreshed for Stage 2)
- Supporting context files loaded: the umbrella plan; `pair-trading-contracts_REF_16-11-26.md` and `phase-blast-radius-registry.md` (re-read after their 16-11-26 revisions); `phase-01-identity_PLAN_16-11-26.md`; the Phase 02 and Phase 07 plans for the interfaces they give and expect; the frozen SPEC. To load at RESEARCH: `process/context/all-context.md`, `architecture.md`, `operating-instructions.md`, `north-star.md`, `decisions.md`, `data-sources/all-data-sources.md`, `tests/all-tests.md`, and the upstream phase reports.
- Execute anchor: `process/features/pair-trading/active/pair-trading_16-11-26/phase-06-supply_PLAN_16-11-26.md`
- Supporting phase files: `process/features/pair-trading/active/pair-trading_16-11-26/pair-trading-contracts_REF_16-11-26.md`, `process/features/pair-trading/active/pair-trading_16-11-26/phase-blast-radius-registry.md`, `process/features/pair-trading/active/pair-trading_16-11-26/pair-trading-umbrella_PLAN_16-11-26.md`
- Open items a fresh agent must check first: which stage is current (umbrella Current Execution State); the emissions source approval and the `retain_raw` answer; which supply-input candidate (REF 12.1) was chosen and approved; for Stage 2, the `budget_shares.json` rows for the borrow hosts and the outcome recorded for B-4 and B-5.
- Next step: the owner answers the three-part approval request in "Stage 1 Research Findings" (emissions source blocked on DefiLlama's terms; supply input B recommended; run time). Then S1-0.5 test baseline and PVL for Stage 1. Nothing is fetched without approval (RIPER-5).

---

## Validate Contract

(placeholder — vc-validate-agent writes this section before EXECUTE)
