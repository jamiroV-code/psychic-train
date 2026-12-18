# Data tracks REPORT: T-1 unlock batch B03 + T-2 governance spaces (17-12-26)

Branch `claude/pt-data-tracks`, PLAN `data-tracks_PLAN_17-12-26.md`, review file `data-tracks_B03-review_17-12-26.md` (also the PR description).

## Outcome

Both parts are built up to the one planned owner pause (draft PR #315). Part 1: all 55 coins without a curated file have an entry, all `proposed`; `check` 76 entries, 0 problems, 21 effective. Part 2: four Snapshot spaces found through project pages, listed for ticks; Snapshot is now read one space per request with a rotation cursor. Still open after the owner's ticks: `approve --batch B03`, the watch hosts of the ticked coins, and the ticked spaces in `governance_spaces.json`, `headlines_json.SPACES` and the tag rules.

## Owner approval (17-12-26)

The owner told the session to proceed ("you can do, continue"). Applied as follows:

- Approved B03 for 52 coins (`approve --batch B03 --on 2026-12-17`, record ref this report). Held as `proposed`, because each row asks the owner a question: `aster-2` (team cliff start, 2026 or 2027), `morpho` (founders' transferability date) and `rain` (which project the coin id is). `check`: 76 entries, 0 problems, 73 effective.
- `unlock-page-watch` hosts: the 40 project hosts of the approved coins added (21 -> 61). `docs.mantle.xyz` is among them; its robots.txt closes the cited page, so the watcher records it as robots-disallowed.
- Four Snapshot spaces written as `verified` (`ethenagovernance.eth`, `etherfi-dao.eth`, `morpho.eth`, `bitdao.eth`) in `governance_spaces.json`, `headlines_json.SPACES` and the `snapshot-governance` tags of `headline_tag_rules.json`. 7 spaces: burst 7, every space every run.

## Part 1: T-1 unlock curation (B03)

Each coin read from the project's own pages only (docs, site, foundation blog, governance repo, node source). No aggregator, news or CoinGecko value. Pages read one at a time per host with robots.txt respected; no page body stored.

| Outcome | Coins |
|---|---|
| has-schedule (6) | arbitrum, morpho, layerzero, world-liberty-financial, aster-2, render-token |
| continuous-emission (18) | monero, bitcoin-cash, zcash, beldex, blockstack, xdce-crowd-sale, venice-token, worldcoin-wld (daily unlock rates); rule-only or rate rows: ethereum-classic, dash, polkadot, cardano, injective-protocol, polygon-ecosystem-token (2%), cosmos (10%, floor 7%), internet-computer, filecoin, canton-network |
| no-schedule-published (17) | stellar, pepe, euro-coin, gatechain-token, okb, nexo, pancakeswap-token, sky, pi-network, leo-token, algorand, htx-dao, kucoin-shares, pieverse, bitget-token, just, rain |
| not-yet-researched (14) | pyth-network, jupiter-exchange-solana, ether-fi, mantle, crypto-com-chain, kaspa, memecore, bitway, pearl-2, lighter, quant-network, shiba-inu, pump-fun, midnight-3 |

Every `not-yet-researched` row carries its reason in the review file: amounts only in a chart (PYTH), unlocks sent to an aggregator (JUP), no start date (ETHFI, MemeCore), robots.txt (Mantle docs), a vote closing today (CRO Proposal 38), script-only pages (Kaspa, Bitway, SHIB), project not identified (pearl-2), terms only on X (LIT), no project page (QNT, PUMP), HTTP 429 (Midnight).

## Part 2: T-2 governance spaces and paging

- Spaces with a project link: ethena `ethenagovernance.eth`, ether-fi `etherfi-dao.eth`, morpho `morpho.eth`, mantle `bitdao.eth`. WLFI links only a custom domain (no space id on a project page): no row.
- Paging: `headlines_json.fetch("snapshot-governance")` sends one request per space (`first: 50`, `where: {space: $space}`, newest first). `snapshot_burst()` = min(spaces, share - 1); the cursor is stored with the source's validators (`headline_store`, as PR #277).
- Burst and cycle: `hub.snapshot.org` share 10 per 60 s, acquire timeout 30 s, job every 300 s. Today 3 spaces: burst 3, cycle 300 s. With all four ticked, 7 spaces: burst 7, cycle 300 s. From 10 spaces on, burst 9 and a full rotation takes ceil(spaces / 9) runs of 300 s.
- Tests (`test_headline_json_sources.py`): one request per space; 25 spaces on the real share ledger stay at 9 per run without waiting near the timeout and three runs cover every space; fewer spaces than the share read all each run; a 429 stops the run and the next run resumes at that space (records read before it kept). MockTransport only, no live call.

## Checks

| Check | Result | UTC | SHA |
|---|---|---|---|
| `pair_trading_unlock_review.py check` | 76 entries, 0 with problems, 21 effective | 07:5x | `86774bb9` |
| Snapshot and governance tests (4 files) | 71 passed, 1 failed (own test assertion), fixed; file rerun 19 passed | 08:4x | `d984fd40` |
| Full `pytest api/tests`, first try | stopped by its 58 min time cap before the summary (no result) | 08:55-09:54 | `bcd94368` |
| `pytest api/tests/pair_trading` | 2,272 passed, 1 skipped, 1 failed: `test_headline_probe` pins one request per 05b source and Snapshot now sent 3; fixed (`34ef1aae`, probe reads the first space only), probe and Snapshot files rerun 22 passed | 09:55-10:22 | `bcd94368`, `34ef1aae` |
| `pytest api/tests` without `pair_trading` | 7,736 passed, 34 skipped, 6 failed, none in a file this branch touches: narrative seed duckdb (2), reddit browser (2), attention PC refresh uptime (1), perp process smoke file lock (1); the same classes as the Bundle B baseline (environment) | 10:24-10:45 | `34ef1aae` |

## Deviations

- D-1 Watch hosts are not written to `sources.json` before approval (PLAN step 2). The `unlock-page-watch` row has one approved host list; B02 added hosts in its approval commit (`c88d39c`), and `test_unlock_schedules_committed.py` requires only approved entries' hosts. The hosts are listed per coin in the review file and are added with `approve`.
- D-2 Proposed spaces are held in the review file, not in `governance_spaces.json` with status `proposed` and method `project-link` (PLAN step 5). The loader (`api/analytics/pair_trading/governance.py`, Untouched) accepts only `verified|unverified|none` and the methods `project-docs|project-site|governance-forum|owner-check`; `unverified` would change those coins' governance state before any tick. Ticked rows will be written `verified` with the existing method names and the linking page as `ref`.
- D-3 Monthly unlocks whose monthly amount is not a whole decimal (ARB team and investors, ZRO, ASTER team) are recorded as `continuous-emission` rows with an `end` and a yearly figure; the page's monthly wording is kept in `kind_text`.
- D-4 `headlines_json.SPACES` stays a test-pinned tuple (PLAN step 6 allows it); ticked spaces are added to it, the map and the tag rules together.
- D-5 Node source read on raw.githubusercontent.com (the github.com page cuts long files) and cited by its github.com page, as B01-B02 cite github.com.

## Follow-ups

- Owner ticks in the review file, then `approve --batch B03 --on <day> --coins <ticked>` with the record ref of this report, the ticked coins' hosts in `unlock-page-watch`, and the ticked spaces; `check` again.
- CRO after the Proposal 38 result (vote closes 17-12-26 18:25 UTC). pearl-2 needs its identity mapping. Midnight answered HTTP 429; recheck later.
- MORPHO founders' start and ASTER team start are read from the page's bounds; owner to confirm (notes in the review file).
