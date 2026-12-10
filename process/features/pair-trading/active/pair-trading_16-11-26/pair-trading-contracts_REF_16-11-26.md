---
name: ref:pair-trading-contracts
description: "Pair Trading program: shared contracts for all nine phases (identity, value envelope, source permissions, bars, budget, endpoints, selection, archives, headline and supply payloads, events, no-verdict gate, seeder). Proposals unless marked EXISTING."
date: 16-11-26
metadata:
  node_type: memory
  type: reference
  feature: pair-trading
---

# Pair Trading - Shared Contracts (REF)

**TL;DR:** This file is the single interface every phase plan writes against. Everything tagged **PROPOSED** does not exist yet and is only a plan-time name; everything tagged **EXISTING** was read in the repo on 16-11-26 at the cited path. A phase plan may not change a contract here: it sends a change request to the contract owner (Phase 01 plan owner / Main), who edits this file.

- Canonical SPEC (frozen, not copied): `process/general-plans/active/pair-trading_16-11-26/pair-trading_SPEC_16-11-26.md` (AC-1..AC-20, C-1..C-20).
- Umbrella: `process/features/pair-trading/active/pair-trading_16-11-26/pair-trading-umbrella_PLAN_16-11-26.md`.
- File ownership: `phase-blast-radius-registry.md` (same folder).
- Tags: EXISTING (read in source), PROPOSED (new name, not in the repo), PREREQ (must be settled before the named step), [INFERENCE] (not observed).

## 0. Reading rules for the three plan writers

1. Use the names in this file exactly. Do not invent a second name for the same thing.
2. Stay inside your phase's rows of the registry. A file not listed for your phase is not yours.
3. Re-check every EXISTING symbol at your phase's RESEARCH step; the checkout had 31 unrelated modified files on 16-11-26 and other lanes are active.
4. Run `vc-agent-strategy-compare` for each phase before writing its plan and record the result in that plan.
5. Nothing here is approval to build. Every phase needs its own PVL, the owner's explicit "ENTER EXECUTE MODE" and an independent EVL.

## 1. Existing code this program builds on (EXISTING, read 16-11-26)

| Need | Path :: symbol | Fact |
|---|---|---|
| Eligible list | `api/analytics/attention/discovery.py :: eligibility(cfg, rows, venues=None, today=None, *, use_ledger=True)`, `eligible_discovery_symbols()`, `load_config()` | `.eligible` is the IN set in universe order. Returns `universe_classes.Universe` (`rows`, `eligible`, `out`, `tradeability`, `volume`, `thin`, `venues`, `data_suspect`). |
| Universe rows | `api/analytics/attention/universe.py :: load_universe_rows()`, `TOP_N = 100`; `api/data/attention/universe_store.py :: read_latest()` | Snapshot `{date, coins:[{id, symbol, market_cap, volume_24h, rank?, name?}]}`; `id` is the CoinGecko id. |
| Narratives | `api/analytics/attention/narratives.py :: load_narratives()`, `memberships(universe_symbols, min_coins, doc)` -> `Memberships` (`visible`, `hidden`, `unassigned`, `primary`, `names`, `as_of`, `status`) | The narrative page builds its lists through `build_discovery` in `discovery.py`. |
| Venue aliases | `api/data/attention/tradeable_markets.py :: ALIASES`, `canonical()`, `load_venues()` | Ticker-alias table only; fail-open by design; not an identity check. |
| Bars (screener) | `api/data/ccxt_adapter.py :: fetch_ohlcv`, `_exchange_lock` (RLock), `_FETCHABLE_TIMEFRAMES = {"15m","1h","4h","1d"}`, `COIN_PROVIDERS`, `resolve_market_symbol`; `api/data/cache.py :: Timeframe` (closed Literal `15m/1h/4h/1d/1w`), `OHLCV_COLUMNS`, `_atomic_to_parquet`, `_atomic_write_json`, `_connect`, `CACHE_ROOT`; `api/data/freshness.py :: RETAIN_BARS` (200 sub-daily) | The `RLock` is serialisation, not a quota. This program does not change any of these files. |
| Workers | `api/main.py :: lifespan` starts `refresh_worker`, `equities_refresh`, `attention_pc_refresh`, `spot_volume_refresh`; `api/data/attention_collector.py` + `deploy/start-collector.ps1` (separate process with heartbeat) | Two existing runtime shapes: in-API worker and standalone process. |
| Routers | `api/main.py` lines 114-126: thirteen explicit `app.include_router(...)` calls | New router is one more include. |
| Nav | `web/components/shell/AppNav.tsx :: ROUTES` (six rows; active when `pathname === href` or starts with `href + "/"`) | `/pairs/` prefix does not match `/pair-trading`. |
| Web API client | `web/lib/api/pairs.ts :: getJson` (base URL fallback, 10 s timeout, keeps API `detail`) | Pattern to copy into a new file; existing client files stay untouched. |
| No-verdict guards | `api/tests/analytics/test_no_verdict_symbols.py` (token scan over `api/` and `web/`), `api/tests/routers/test_screener_no_verdict_contract.py`, `api/tests/analytics/test_no_narrative_verdict_fields.py` | New code must not contain any token in `TOKENS`. These three files are not edited. |
| E2E seeding | `web/playwright.config.ts` webServer chains `seed_e2e_cache.py && seed_e2e_equities.py && uvicorn`; `api/scripts/seed_e2e_cache.py :: _guard()`, `seed_pairs`, `check_pairs_results` | A second chained seeder script is an existing precedent (`seed_e2e_equities.py`). |
| Test isolation | `api/tests/conftest.py :: isolated_cache` (opt-in); env defaults `SCREENER_REFRESH_WORKER=0`, `SCREENER_FALLBACK_PROVIDERS=""` | Every new test module that can reach a cache path needs a module-level autouse fixture depending on `isolated_cache` (all-tests.md rules 3, 9, 10). |
| `/pairs` | `api/routers/pairs.py`, `web/app/pairs/**`, `web/components/pairs/**`, `web/e2e/pairs.spec.ts`, `api/data/pairs_universe.json` | Out of scope. Never edited by any phase (SPEC Out Of Scope, AC-1). |
| Perp lane | `process/general-plans/active/perp-stance_10-11-26/` (plan + SPEC); worktree `C:/Users/jamir/Documents/my_site-perp-stance-s1`; perp S1 code IS in this checkout (merged PR #251; re-read 17-11-26, Phase 02 research R1): `api/data/perp/{hl_snapshot,paths,textlog}.py`, `api/scripts/collect_perp.py`, `deploy/run-perp-collector.ps1`; store root `api/data/perp/paths.py :: perp_root()` (`SCREENER_PERP_ROOT` or `<cache>/perp`); local files `api/data/cache/perp/hl_snapshot/{BTC,ETH}/2026-11.jsonl` and `_last_run_hl-snapshot.json` | Perp S1 is an hourly one-shot `metaAndAssetCtxs` job on `api.hyperliquid.xyz` (caller C6, section 9); perp S2 jobs are planned and not authorized (C7). The 16-11-26 text "no perp source code in this checkout" was wrong and is corrected here. Read-only for this program: nothing here reads, writes or locks the perp store; no integration is assumed or required (C-5, C-9). |

Not in the repo on 16-11-26 (grep): any `pair_trading` module, any Bybit, OKX, Snapshot or DefiLlama-emissions caller, any minute-bar store, any headline or unlock adapter. Since then Phase 01 added the `pair_trading` modules and `api/scripts/pair_trading_identity_probe.py` (the first Bybit caller); the rest was not re-checked.

## 2. Names (PROPOSED)

| Thing | Name |
|---|---|
| Web routes (final workspace: exactly three views) | `/pair-trading` (Screen), `/pair-trading/pair` (Pair), `/pair-trading/timeline` (Timeline). No other top-level view exists. |
| Shared section surfaces (not views) | section status panel (source and collection diagnostics), headline side lane, coin detail drawer, selection bar |
| Nav label | `Pair Trading` (the existing `Pairs` row is unchanged) |
| API prefix | `/api/pair-trading` |
| Python packages | `api/data/pair_trading/`, `api/analytics/pair_trading/`, `api/models/pair_trading/`, `api/routers/pair_trading/`, `api/tests/pair_trading/`, `api/scripts/pair_trading_seed/` |
| Web folders | `web/app/pair-trading/`, `web/components/pair-trading/`, `web/lib/pair-trading/`, `web/lib/api/pair-trading/`, `web/lib/types/pair-trading/` |
| Cache root | `cache.CACHE_ROOT / "pair_trading"`, that is `api/data/cache/pair_trading/` by default or `$SCREENER_CACHE_ROOT/pair_trading/` when that variable is set; already gitignored by the existing `api/data/cache/*` rule (`.gitignore:18`, `git check-ignore -v` 17-11-26); no `.gitignore` edit is planned. Every path written `cache/pair_trading/...` in this file and in the phase plans means this folder, built in code from `cache.CACHE_ROOT` at call time. A repo-root `cache/` folder is not ignored and is never used. |
| API module ids (one router, model, analytics and seed module each; an API module is not a tab) | `universe`, `collection`, `screen`, `pair`, `headlines`, `supply`, `timeline`, `conditions` |

Where each phase's result is shown:

| Phase | Surface |
|---|---|
| 01 | `/pair-trading` shows the coin list (universe, narratives, per-source identity states) and the status panel. This list later sits beside the Screen chart; it is not a separate view. |
| 02 | collection diagnostics inside the section status panel |
| 03 | the chart and controls are added to `/pair-trading`, which is then labelled Screen; plus the "Co-movement with BTC" chart tab, the co-movement columns in the coin list and the co-movement block in the coin drawer (section 17) |
| 04 | `/pair-trading/pair`, including the legs' co-movement context and BTC exposure at the split (section 17) |
| 05 | headline side lane in the section layout, visible beside all three views |
| 06 | interim: an "Unlocks and supply" block in the coin detail drawer; final placement in the Pair evidence panel and the Timeline (Phase 07) |
| 07 | `/pair-trading/timeline` and the per-leg evidence panel on the Pair view |
| 08 | a conditions strip on the Screen view and on the Pair view |

## 3. Integration points with one owner (PROPOSED)

Registration is explicit, as in the rest of the repo (`api/main.py` lists every router). A shared file has one holder at a time; the registry records the holder and the transfer order. Under the supervised loop one phase executes at a time, so a transfer happens when the holding phase is VERIFIED and the next phase enters EXECUTE. Each phase adds only its own lines.

| Entry point | First owner | Later holders (each adds its own lines only) |
|---|---|---|
| `api/main.py` | Phase 01: one import, one `include_router` | none. D-PT-2 was answered 17-11-26 (separate process), so Phase 02 adds no `start_from_env` / `stop_worker` lines |
| `api/routers/pair_trading/__init__.py` | Phase 01: `router = APIRouter(prefix="/api/pair-trading")` and `router.include_router(universe.router)` | every phase that adds an API module adds one import and one include, in execution order |
| `api/scripts/seed_e2e_pair_trading.py` | Phase 01: guard, then `universe.seed()` and `universe.check()` | every phase adds one explicit call to its `api/scripts/pair_trading_seed/<id>.py` (`seed(today) -> dict`, `check(facts) -> list[str]`) |
| `api/data/pair_trading/sources.json` | Phase 01: all candidate rows, every one `pending` | each phase edits only its own rows (approval record, validated fields) or adds a row for a newly validated source |
| `api/data/pair_trading/identity.json` | Phase 01: eligible-coin rows, owner-reviewed | 02 adds owner-reviewed rows under `references` (conversion markets, BTC reference; section 5 rule 8) and, through identity probe v2 (section 5 rule 12), the owner-approved differences in the `coins` block: newly verified spot rows, perp rows verified under rules 9 and 10, Hyperliquid quote corrections (rule 11) and an entry for each eligible coin missing from the registry. A later phase may add market rows only for its own approved sources. Every added or changed row gets the same owner review before use. |
| `api/data/pair_trading/collector_jobs.py` | Phase 02: explicit list of collector jobs (bar and conversion jobs) | 04 adds its CoinGecko row 2 and row 3 job lines (no venue activity job, owner 2026-11-29). `collector.py` reads this list and is not edited by 04. |
| `api/data/pair_trading/budget_shares.json` | Phase 02: one row per venue host its bar and conversion adapters call, share from P-PT-INV, owner-approved (section 9, CR-05-1) | 05 (announcement hosts), 06 Stage 2 (borrow hosts); actual order follows execution order (Phase 04 adds no row, owner 2026-11-29). `budget.py` is never edited by a later phase. |
| `web/components/shell/AppNav.tsx` | Phase 01: one row `{ href: "/pair-trading", label: "Pair Trading" }` | none |
| `web/lib/pair-trading/views.ts` + `web/components/pair-trading/SectionNav.tsx` | Phase 01: no sub-navigation is rendered while only one surface exists | 03 (label Screen), 04 (adds Pair), 07 (adds Timeline). A link is added by the phase that ships the view, so no link ever points at something unbuilt. |
| `web/app/pair-trading/layout.tsx` | Phase 01: header, status panel, selection bar | 05 (mounts the headline side lane) |
| `web/app/pair-trading/page.tsx` | Phase 01: coin list | 03 (chart and controls), then 08 (conditions strip) |
| `web/app/pair-trading/pair/page.tsx` | Phase 04 | 08 (conditions strip), then 07 (evidence panel) |
| `web/components/pair-trading/status/SectionStatus.tsx` | Phase 01: source status list | 02 (collection diagnostics block) |
| `web/components/pair-trading/coin/CoinDetail.tsx` | Phase 01: identity detail | 03 (co-movement block, CR-CM-1), then 06 Stage 2 (unlocks and supply block) |
| `web/components/pair-trading/coins/CoinTable.tsx` | Phase 01: coin list | 03 (the "Since anchor" cell with its per-coin show/hide toggle, SPEC outcome 11, and the co-movement columns, CR-CM-1), then 08 (aggregate-price cell, section 16.4); each phase adds only its own lines |
| `web/islands/entry.js` (EXISTING) | Phase 03: one mount export | 04, then 07 |
| `web/playwright.config.ts` (EXISTING) | Phase 01: one chained seeder command and env names (section 14) | a phase needing a new E2E env name adds it while it holds the file |
| `web/lib/pair-trading/selection.ts`, `api/models/pair_trading/common.py`, `events.py` | Phase 01 | frozen; change only through the contract owner. CR-CM-1 (20-11-26): Phase 03 adds the `chart` and `cm` parameters to `selection.ts` and its tests, own lines only |
| No-verdict gate helpers | Phase 01 | each phase adds its own models and responses to the gate's explicit lists (section 13) |
| `deploy/README.md`, `process/context/**`, `process/MASTER-PLAN.md` | not owned by any phase plan | edits go through the Master Planner / UPDATE PROCESS; Phase 09 proposes the text |
| `.github/**` | nobody | never touched; Binance returns HTTP 451 to GitHub runners (`api/data/attention/spot_volume.py`), so all collection is on the owner's PC |

`GET /api/pair-trading/section` (Phase 01) returns the universe date and count and every source's status; it carries no view list.

## 4. Value envelope and missing states (PROPOSED; AC-2, AC-3, AC-12, AC-20, C-3, C-8)

File: `api/models/pair_trading/common.py` (Phase 01). TypeScript mirror: `web/lib/types/pair-trading/common.ts` (Phase 01).

```python
ValueState = Literal[
    "ok", "stale",
    "source-unavailable",        # source failed; last good value may still be carried, dated
    "identity-unverified",       # value is ALWAYS None
    "no-market-data-source",     # coin has no verified market on any approved source
    "not-covered",               # coin is outside this measure's coverage list
    "missing",                   # source answered, this value absent
    "unavailable-input",         # a derived measure lacks one input
    "not-enough-history",
    "not-collected-yet",         # forward-only series before its first sample
    "anchor-not-covered",        # no collected bar at the anchor (NOT a late listing, see 8.4)
    "conversion-unavailable",    # native bar exists, no verified quote->USD bar at that time (8.6)
    "source-not-approved",       # adapter refused: no approval record (section 6)
]

class Provenance(BaseModel):
    source_id: str               # key in sources.json
    source_label: str
    venue: str | None = None     # exchange name when the value is venue-specific
    observed_at: str | None      # the source's own time for the value, ISO-8601 Z
    fetched_at: str | None       # when this site fetched it
    unit: str | None = None      # e.g. "tokens", "percent", "USD per coin"
    quote: str | None = None     # native quote of the market the value came from: USDT | USDC | USD
    fx_source_id: str | None = None    # quote->USD conversion series used; None when quote == USD
    fx_observed_at: str | None = None  # time of the conversion bar used

class Sourced(BaseModel, Generic[T]):
    value: T | None
    state: ValueState
    reason: str = ""             # short plain text; never a verdict
    prov: Provenance | None = None
    unavailable_since: str | None = None

class SourceStatus(BaseModel):
    source_id: str; label: str; family: str
    state: Literal["ok", "stale", "unavailable", "not-approved", "not-collected-yet"]
    last_success_at: str | None; unavailable_since: str | None
    covered: int; total: int     # coins covered / universe size
    reason: str | None = None    # CR-P06-REASON (08-12-26): one PAIR_TRADING_CLOSED_CODES code only (sanitize_pair_trading_reason); "review needed" -> "archive_flagged"; never raw text, counts, paths or URLs; None = no reason

class Coverage(BaseModel):
    shown: int; hidden: int; unavailable: int; total: int
```

Invariants (model validators, tested in Phase 01):

1. `state == "ok"` requires `value is not None` and `prov` with `source_id` and `observed_at`.
2. `state == "identity-unverified"` requires `value is None`.
3. `value is not None` is allowed only for `ok`, `stale`, `source-unavailable` (last good data, with `unavailable_since`).
4. No numeric default. A field that can be missing is `Sourced[...]`, never a bare `float = 0`.
5. Every response model in the section carries `sources: list[SourceStatus]` and `generated_at`.
6. Staleness thresholds are per source family and declared next to the adapter; the envelope only reports the result.

## 5. Identity registry (PROPOSED; AC-3, C-16)

Files (Phase 01): `api/data/pair_trading/identity.json` (reviewed, committed, owner-approved content), `api/data/pair_trading/identity.py` (reader), `api/scripts/pair_trading_identity_probe.py` (owner-PC probe that writes a proposal file under the cache root and never edits the reviewed file). The probe, its test and fixtures, and the `coins` block of `identity.json` transfer to Phase 02 for identity probe v2 (rule 12; registry).

Key: the CoinGecko id carried by the universe snapshot row (`id`), not the ticker.

```json
{
  "as_of": "YYYY-MM-DD", "status": "proposed | reviewed",
  "coins": {
    "<coingecko-id>": {
      "symbol": "SHIB",
      "alt_ids": ["<second CoinGecko id form>"],
      "markets": [{
        "source_id": "binance-usdm", "market": "1000SHIBUSDT", "kind": "perp | spot",
        "quote": "USDT", "multiplier": 1000,
        "status": "verified | unverified | none | legacy",
        "evidence": {"method": "venue-field | venue-announcement | third-party-mapping | owner-check | price-consistency",
                     "ref": "<url or report path>", "checked_at": "YYYY-MM-DD"},
        "listing_start": {"date": "YYYY-MM-DD", "at": "<ISO-8601 UTC instant, only when the venue field or announcement gives a time, else null>",
                          "basis": "venue-onboard-field | venue-announcement | unknown"},
        "valid_from": null, "valid_to": null
      }],
      "lineage": [{"prior_symbol": "MKR", "change": "rename | redenomination", "ratio": null,
                   "effective_date": null, "evidence": {"ref": "..."}}]
    }
  }
}
```

Rules:

1. Data attaches to a coin only through a `markets` row with `status == "verified"`. `unverified` yields `identity-unverified` and no figure. A coin with no `verified` row on any approved price source reads `no-market-data-source` and stays in the list.
2. A ticker-only match is `unverified`. Default rule for `verified` (technical default, no owner question): the venue's own instrument list has the market active, an independent mapping names the same CoinGecko id, and research raised no flag. Anything flagged, and any coin where the two disagree, stays `unverified` until a venue field, venue announcement or owner check is recorded. The owner reviews and approves the registry content once (Phase 01 Step G) before its `status` becomes `reviewed`; that review is the gate.
3. `multiplier` is read from a venue contract field or announcement, never from the symbol spelling. Prices are divided by `multiplier` at the adapter boundary; every stored bar is in "quote per one coin".
4. Renames show one coin with the change marked. A legacy market is joined to the current one only through `lineage`; a redenomination needs `ratio` with evidence, otherwise history before the change is `identity-unverified`.
5. `listing_start.basis == "unknown"` is the default. The first collected bar is never used as a listing date (section 8.4).
6. `identity.py` interface: `load_registry() -> Registry`, `markets_for(coin_id, family) -> list[Market]`, `verified_market(coin_id, source_id) -> Market | None`, `state_for(coin_id, source_id) -> ValueState`, `to_coin_units(price, market) -> float`.
7. Known traps to seed as fixtures and as first real rows (FROM-RESEARCH 15-11-26, to be re-probed): PUMP (Bybit `PUMPFUNUSDT`; Binance perp mapping disputed), old Binance spot `LITUSDT` is not Lighter, SHIB/PEPE thousand-unit perps, TON->GRAM, MKR->SKY (redenomination), MATIC->POL, RNDR->RENDER, ADA on Hyperliquid (mapping null), PEARL (builder-dex only), 17 coins with a second CoinGecko id form.
8. Reference series outside the eligible list (CR-PT-02-2): `identity.json` has a second block `references`, keyed by a reference id, with the same market-row shape and the same evidence and review rules: `usdt-usd`, `usdc-usd` (one per non-USD quote in use) and `btc-reference`. They are never shown as universe coins and never counted in coverage. `markets_for` and `verified_market` accept a reference id. If BTC is in the eligible list, `btc-reference` points at the same verified markets; if it is not, the BTC-relative mode and the conditions numbers still have their reference. **Storage of `btc-reference` (Main ruling 2026-11-21, CR-PT-02-6):** `btc-reference` bars are not collected separately. A `btc-reference` market whose (`source_id`, `market`) equals a `verified` market of a universe coin is read from that coin's series folder (today `bitcoin`), with no second copy and no extra venue request; a `btc-reference` market with no matching coin series reads `not-collected-yet`. The conversion references `usdt-usd` and `usdc-usd` are not universe-coin markets and keep their own collected series (section 8.1).
9. **Perp identity rule (D-PT-PERP; owner "go ahead" 2026-11-17; evidence method `venue-field`).** A perp market P on Binance USD-M (`binance-usdm`) or Bybit linear (`bybit-linear`) is `verified` for coin C only when all of these hold:
   1. P is listed active as a perpetual: Binance `exchangeInfo` `contractType == "PERPETUAL"`, `status == "TRADING"`, `underlyingType == "COIN"`; Bybit linear `instruments-info` `contractType == "LinearPerpetual"`, `status == "Trading"`, `isPreListing == false`.
   2. The venue's own index-constituent list for P names a spot market that is already `verified` for C (a `binance-spot` or `bybit-spot` row): Binance `GET /fapi/v1/constituents?symbol=<P>` has an entry whose (`exchange`, `symbol`) is that row; Bybit `GET /v5/market/index-price-components?indexName=<index of P>` has an entry whose (`exchange`, `spotPair`) is that row. "Already verified" means verified in the reviewed registry, or proposed verified in the same probe-v2 run; in the second case P can be approved only together with that spot row in the same owner review.
   3. `multiplier` comes from the venue. Bybit: the matching component's `multiplier` field. Binance (no such field): the power of ten m (1, 10, 100, 1,000, ...) for which `|indexPrice / (m x linked spot price) - 1| <= 0.005`, with `indexPrice` from `GET /fapi/v1/premiumIndex?symbol=<P>` and the linked spot price from that spot market's venue ticker, both read in the same UTC minute. Exactly one m must satisfy the bound.
   4. Any disagreement leaves P `unverified` with the reason as a flag: entries that name two different coins, no entry matching a verified spot row of C, an empty list, a Bybit `multiplier` that is not a power of ten, no single m within 0.5% (Binance), or a base-asset spelling that disagrees with the venue multiplier (rule 3: the spelling only raises a flag, it never sets the multiplier).
   5. Evidence: `method: "venue-field"`, `ref` = the constituents or index-components request, `checked_at`.
10. **Hyperliquid as a second venue (evidence method `price-consistency`, new 2026-11-17).** A `hyperliquid-perp` market H named N is `verified` for coin C only when all of these hold:
    1. H is in `meta` and not `isDelisted`.
    2. N equals C's symbol, or `k` + C's symbol (Hyperliquid's thousand-unit form).
    3. C already has a Binance USD-M or Bybit linear perp that is `verified` under rule 9 (reviewed, or approved in the same owner review). Hyperliquid is never the only verified perp venue of a coin.
    4. Price consistency: with H's `oraclePx` from `metaAndAssetCtxs` and the last price p of one of C's verified spot markets (its USDT market where one exists), both read in the same UTC minute, exactly one power of ten m satisfies `|oraclePx / (m x p) - 1| <= 0.01`. That m is the `multiplier`. m must be 1,000 when N has the `k` prefix and 1 otherwise; any other result is a flag.
    5. Evidence: `method: "price-consistency"`, `ref` = the `metaAndAssetCtxs` request and the spot ticker used, with both read times, `checked_at`.
    Otherwise H stays `unverified`, unless the owner checks it by hand (`owner-check`). Accepting the new method means adding `"price-consistency"` to `Evidence.method` in `api/models/pair_trading/universe.py` and to the `Evidence` union in `web/lib/types/pair-trading/universe.ts`. Phase 02 makes that one-value change by transfer (registry).
11. **Hyperliquid quote (correction 2026-11-17).** Hyperliquid's contract specifications (https://hyperliquid.gitbook.io/hyperliquid-docs/trading/contract-specifications, read 17-11-26 by Phase 02 research R2) say perp prices are oracle prices denominated in USDT, with USDC as collateral. Only the PURR and HYPE perps are USDC-denominated. The Phase 01 probe hard-codes `quote: "USDC"` for every Hyperliquid row, so all 52 `hyperliquid-perp` rows have the wrong `quote`. None of them is `verified`, so no figure was ever converted with the wrong rate. Probe v2 sets each row's quote from that page, re-read at probe time (USDT, or USDC for the names the page lists). The correction goes through the owner's review of the differences. A Hyperliquid bar is converted with the conversion series of its corrected quote (section 8.6).
12. **Identity probe v2 (owner-approved 2026-11-17; Phase 02 Step 0.10, before any other Phase 02 build).** Changes to `pair_trading_identity_probe.py`:
    1. The independent mapping is read per exchange through CoinGecko `GET /coins/{id}/tickers` filtered by `exchange_ids` (`binance`, `bybit_spot`) and paged to the last page. The coin-detail ticker list used before left BNB, XRP and AVAX (31 of 73 coins in all) with no verified market [INFERENCE: that list is truncated].
    2. Hyperliquid quote per rule 11.
    3. The coin list is the eligible list of the PC's universe snapshot plus the registry coins. That way an eligible coin with no registry entry (registry 73, PC 74) gets a proposed entry under the normal rules.
    4. Perp rules 9 and 10.
    5. The probe is re-run on the owner's PC; it writes only its proposal and report under `cache/pair_trading/identity_probe/`.
    6. The owner re-approves only the differences against the reviewed registry. Approved differences are written to `identity.json` and `status` stays `reviewed`; rejected ones are not written.
    New calls go only to hosts the Phase 01 probe rows already list. The owner's 17-11-26 approval of the probe fix and the perp rule covers them.

## 6. Source registry, permissions and per-source gates (PROPOSED; C-1, C-12, AC-20)

File: `api/data/pair_trading/sources.json` + reader `api/data/pair_trading/sources.py`. Phase 01 creates the file with every candidate below as `pending`. A row is a **candidate only** until its phase has validated it (documentation and terms read, real shape pinned) and the owner has approved it; each phase edits only its own rows.

```json
{"id": "curated-unlock-schedules", "label": "Curated unlock schedules", "family": "unlocks",
 "hosts": [], "docs_url": "...", "key_required": false,
 "phase": "06",
 "approval": {"status": "pending | approved | rejected", "date": null,
              "scope": {"collect": false, "retain": false, "display": false, "retain_raw": false},
              "record_ref": "<phase report path or approvals-store reference>"},
 "stale_after_seconds": 172800}
```

Gate rules:

1. `sources.permits(source_id, action)` is called by every adapter before an HTTP client is built. Anything but `approved` with the needed scope returns the `source-not-approved` state and makes no request (fail closed). A test proves no client is constructed.
2. Approval follows the existing workflow in `process/context/data-sources/all-data-sources.md` ("New dataset workflow": REA findings, alternatives, one adapter, redistribution check; a scrape needs an approval record in the private store). Keyless or public access is not permission. The owner's approval is recorded once per source in the phase report and reflected in the fragment file by the executing phase.
3. Documented endpoints first. An undocumented site endpoint (Binance announcements, Upbit, Binance margin) is not used unless the owner approves it explicitly as such. Bot checks are never bypassed (D-16).
4. A phase cannot reach VERIFIED with a required source still `pending` (section 12 lists required minimums). `source-not-approved` is a runtime state, not a completion state.
5. Vendor verdict fields are dropped at the adapter boundary by an allow-list projection (field names listed in the adapter). They are never written to disk and never reach a model.

Candidate sources and owning phase (all `pending`; hosts marked NEW have no caller in the repo today):

| Family | Candidate source | Host | Phase | Note |
|---|---|---|---|---|
| universe, identity ids | CoinGecko coin detail and exchange tickers; probe v2 (17-11-26) reads `GET /coins/{id}/tickers?exchange_ids=` per exchange, paged | `api.coingecko.com` (EXISTING caller: attention jobs, `symbol_index`) | 01 probe; 02 probe v2 | Shared free limit with the attention jobs; probe stops at the first 429. |
| identity, instrument lists | Binance `exchangeInfo` spot and USD-M; for the perp rule (section 5 rule 9) `GET /fapi/v1/constituents`, `GET /fapi/v1/premiumIndex` and the linked spot ticker | `api.binance.com` (EXISTING), `fapi.binance.com` (NEW) | 01 probe; 02 probe v2 | `onboardDate` is a listing-start basis. |
| identity, instrument lists | Bybit instruments-info; for the perp rule `GET /v5/market/index-price-components` | `api.bybit.com` (NEW) | 01 probe; 02 probe v2 | `launchTime` is a listing-start basis. |
| identity, instrument lists | Hyperliquid `meta`; for rule 10 `metaAndAssetCtxs` (`oraclePx`) | `api.hyperliquid.xyz` (EXISTING through ccxt) | 01 probe; 02 probe v2 | No listing date in `meta`. |
| bars, activity | Binance USD-M / spot klines, funding, open interest; Bybit documented history; Hyperliquid `candleSnapshot`, `metaAndAssetCtxs` | as above | 02 (bars); activity not collected from these venues (Phase 04 uses Phase 02 bars and CoinGecko rows 2 and 3, owner 2026-11-29) | Source order per coin is a technical default chosen from evidence at Phase 02 research (coverage, history depth, weight cost, quote) and written into the Phase 02 plan. The owner approves each source, not the order. |
| quote -> USD conversion | Chosen 17-11-26 (owner): Bitstamp `usdtusd` and `usdcusd` (row `bitstamp-spot`), after a one-time probe that keeps no data and measures the share of 1m bars with trades over 7 days; a quote under 90% uses Kraken `USDTUSD` / `USDCUSD` (row `kraken-spot`) instead; no peg | `www.bitstamp.net` (NEW); fallback `api.kraken.com` (EXISTING caller: spot volume worker) | 02 | P-PT-FX, section 8.6. Must cover every collected interval or the interval is `conversion-unavailable` for that quote. |
| unlocks | Owner-curated schedule file (owner 2026-11-18): one reviewed file per coin, `api/data/pair_trading/unlock_schedules/<coin_id>.json`, built from each project's own documents with one project link per event and approved by the owner entry by entry (row `curated-unlock-schedules`). Rejected: DefiLlama `emissionsIndex` (2026-11-17; undocumented file, terms) and the paid Pro API. Mobula not pursued (2026-11-18) | none: a repo file; curation reads project pages by paced agent reads, not by the daily job | 06 Stage 1 | Section 12.1. No vendor schedule feed. |
| unlocks: cited-page watcher | Once a day, each URL cited by approved entries; only status, `ETag`, `Last-Modified` and a body hash are kept, never the page (row `unlock-page-watch`) | the project domains cited by approved entries (NEW), listed in the row's `hosts` and approved batch by batch | 06 Stage 1 | Section 12.1. Robots respected; a bot check or refusal is never worked around (D-16). |
| unlocks: on-chain evidence | XRPL `account_objects` with `type: escrow` for Ripple's escrow accounts (row `xrpl-escrow`); another chain only where a schedule is provable on chain, each with its own approval | candidate `xrplcluster.com` (NEW) | 06 Stage 1 | Section 12.1. Evidence check only; never the schedule. |
| supply inputs: circulating and maximum supply (CR-06-1) | Chosen 17-11-26: B, CoinGecko `GET /coins/markets` by CoinGecko id list, row `coingecko-supply`, with a free Demo key (section 12.1). A (the emissions files' own figures) is dropped with the emissions source | `api.coingecko.com` (EXISTING caller: attention jobs) | 06 Stage 1 | Section 12.1. |
| supply: exchange balances | DefiLlama `protocol/{exchange}` | `api.llama.fi` (EXISTING caller: `attention/defillama.py`) | 06 | Not built: no approved source (owner 2026-12-08, Q10; CR-P06-2B). Row `defillama-exchange-balances` stays `pending`, never called. |
| supply: staking | Each chain's own public endpoint | per chain (NEW) | 06 | Not built: no approved source (owner 2026-12-08, Q9/Q14; CR-P06-2B). No row added. |
| supply: borrow | Bybit documented margin endpoint (`bybit-margin`, approved 2026-12-08); OKX rejected 2026-12-08 (terms 9.4) | `api.bybit.com` (EXISTING row) | 06 | Venue hosts: section 9 applies. CR-P06-2B. |
| supply: labelled transfers, buyback/burn | Not built: no approved source (owner 2026-12-08; B-4 / B-5 closed as not built; CR-P06-2B) | - | 06 | No adapter, no row. |
| headlines | Publisher feeds (about a dozen) | per publisher (NEW) | 05 | One approval per publisher; terms not yet read. |
| announcements | Bybit, OKX, KuCoin, Bitget, Bithumb documented endpoints | per venue (NEW) | 05 | Venue hosts: section 9 applies. 09-12-26 (CR-P05-1): Bybit approved (05a), OKX and Bithumb rejected, KuCoin and Bitget pending (owner terms check). |
| announcements: instrument changes (CR-P05-1) | Bybit `GET /v5/market/instruments-info` (`spot`, `linear`) listing/delisting diff, row `bybit-instrument-changes` | `api.bybit.com` (EXISTING row) | 05a | First snapshot is baseline-only; title = the instrument `symbol` verbatim. |
| service status (CR-P05-1) | Statuspage `GET /api/v2/incidents.json` (Kraken, Coinbase, Solana, Base); `GET /v3/summary.json` (Arbitrum, Optimism) | the 6 `status.*` hosts (NEW) | 05a | Incident metadata + status link only. |
| governance | Snapshot GraphQL | `hub.snapshot.org` (NEW) | 07 | Section 11.2. |
| market-wide events | Market-wide rows of the announcement lane (default, inside the SPEC); an owner-reviewed dated list only if the owner asks for one | - | 05 collects, 07 shows | Section 11.3. |

Approval status (owner decisions 2026-11-17; the executing phase writes each row's approval record into `sources.json` and its phase report):

| Source id | Host | Status | Scope | Date | `record_ref` | Note |
|---|---|---|---|---|---|---|
| `binance-spot` | `api.binance.com` | approved | collect, retain, display; `retain_raw` no | 2026-11-17 | `phase-02-collection_REPORT_16-11-26.md` | share 1,200 weight / 60 s (section 9) |
| `bybit-spot` | `api.bybit.com` | approved | collect, retain, display; `retain_raw` no | 2026-11-17 | `phase-02-collection_REPORT_16-11-26.md` | share 50 requests / 5 s |
| `bitstamp-spot` (conversion) | `www.bitstamp.net` | approved | collect, retain, display; `retain_raw` no | 2026-11-17 | `phase-02-collection_REPORT_16-11-26.md` | family `conversion`, never `bars` (R-3, 18-11-26: a `bars` row would add a price column to the coin list); markets `usdtusd`, `usdcusd`; share 600 requests / 600 s. The first call is the one-time fill probe (no data kept). The `references` rows `usdt-usd` and `usdc-usd` name the market used per quote |
| `kraken-spot` (conversion fallback) | `api.kraken.com` | pending until the Bitstamp probe | collect, retain, display, for a quote only if its Bitstamp 1m share is under 90% | decision 2026-11-17 | `phase-02-collection_REPORT_16-11-26.md` | family `conversion`, never `bars` (R-3, 18-11-26); no share approved for `api.kraken.com`; a fallback needs an owner-approved `budget_shares.json` row before its first call |
| `binance-usdm`, `bybit-linear`, `hyperliquid-perp` | `fapi.binance.com`, `api.bybit.com`, `api.hyperliquid.xyz` | pending | - | - | - | wait until probe v2 verifies perp markets under section 5 rules 9 and 10 and their shares are approved (proposed: fapi 480 weight / 60 s, Hyperliquid 240 weight / 60 s) |
| `coingecko-supply` | `api.coingecko.com` | approved | collect, retain; `retain_raw` no; display asked at Phase 06 Stage 2 | 2026-11-17 | `phase-06-supply_REPORT_16-11-26.md` | `/coins/markets` with a free Demo key (`key_required` true; section 14); daily 12:00 local with catch-up |
| `curated-unlock-schedules` | none (repo file) | approved | collect (read the repo's own folder), retain; the exact bytes of the reviewed file are archived (our own content, so `retain_raw` does not apply); display asked at Phase 06 Stage 2; each coin entry approved by the owner per batch | 2026-11-18 | `phase-06-supply_REPORT_16-11-26.md` | owner's choice of unlock source |
| `unlock-page-watch` | the cited project domains; `hosts` grow with each approved batch | approved | collect (`HEAD`, or `GET` hashed and discarded), retain (metadata only); `retain_raw` no; display no | 2026-11-18 | `phase-06-supply_REPORT_16-11-26.md` | a host is called only after its batch is approved and only where robots allow |
| `bybit-margin` | `api.bybit.com` (existing `budget_shares.json` row, share 50 requests / 5 s, unchanged) | approved | collect, retain, display; `retain_raw` no | 2026-12-08 | `phase-06-supply_PLAN_16-11-26.md` Stage 2b supplement (Q11; CR-P06-2B) | keyless `GET /v5/spot-margin-trade/data?vipLevel=No VIP`, 1 call a day from the archive task through `budget.acquire/report`; shown as "Bybit hourly borrow rate (No VIP)" and "per-account borrow cap", never as available supply |
| `okx-margin` | `www.okx.com` | rejected | - | 2026-12-08 | `phase-06-supply_PLAN_16-11-26.md` Stage 2b supplement (Q12; CR-P06-2B) | OKX API Agreement 9.4 forbids display of Market Data (public endpoints included) to third parties without written consent; no `budget_shares.json` row |
| `bybit-announcements` | `api.bybit.com` (existing row, 50 requests / 5 s, unchanged) | approved | collect, retain, display; `retain_raw` no | 2026-12-09 | `phase-05-headlines_PLAN_16-11-26.md` Phase 05a section (Q2; CR-P05-1) | title, time, link to Bybit only; every 300 s |
| `bybit-instrument-changes` | `api.bybit.com` (existing row) | approved | collect, retain, display; `retain_raw` no | 2026-12-09 | same (Q8; CR-P05-1) | every 900 s; Phase 01 `bybit-instruments` scope unchanged |
| `status-kraken`, `status-coinbase`, `status-solana`, `status-base`, `status-arbitrum`, `status-optimism` | the 6 `status.*` hosts (section 9 rows, share 6 / 60 s each) | approved | collect, retain, display; `retain_raw` no | 2026-12-09 | same (Q4; CR-P05-1, CR-P05-2) | family `service-status`; every 300 s |
| `okx-announcements`, `bithumb-announcements` | `www.okx.com`, `api.bithumb.com` | rejected | - | 2026-12-09 | same (Q1; CR-P05-1) | OKX API Agreement 9.4; Bithumb terms non-commercial only |
| 05b official: `sec-press`, `sec-filings` (`www.sec.gov`), `sec-submissions` (`data.sec.gov`, row only, no job until the owner names CIKs), `fed-press`, `fed-speeches`, `cftc-press` (off: feeds disabled by the publisher, daily retry), `bls-latest` (on only if the declared UA is accepted), `ecb-press` (CR-P05-11) | as named | approved | collect, retain, display; `retain_raw` no | 2026-12-09 | `phase-05-headlines_PLAN_16-11-26.md` section 13 (owner Q-B1, Q-B2, Q-B10) | `SEC_EDGAR_USER_AGENT` env var (SEC, BLS); value never in the repo; `stale_after_seconds` = 3 x cadence |
| 05b publisher and protocol: `gdelt-crypto`, `rekt-news`, `github-releases` (<= 10 universe repos), `github-advisories` (keyless), `snapshot-governance` (holder 07 -> 05, universe spaces only) (CR-P05-11) | `api.gdeltproject.org`, `rekt.news`, `github.com`, `api.github.com`, `hub.snapshot.org` | approved | collect, retain, display; `retain_raw` no | 2026-12-09 | same (Q-B3, Q-B4, Q-B5, Q-B12 G-b) | title + link + time only; GDELT and ECB/Fed attribution shown |
| `xrpl-escrow` | one XRPL public server (candidate `xrplcluster.com`) | pending | proposed: collect, retain; `retain_raw` no; display no in Stage 1 | decision 2026-11-18 (on-chain checks, XRP first) | `phase-06-supply_REPORT_16-11-26.md` | the server is approved after Phase 06 Step S1-0.7 reads the method page and the server's terms |
| `defillama-emissions` | `defillama-datasets.llama.fi` | rejected | - | 2026-11-17 | `phase-06-supply_REPORT_16-11-26.md` | undocumented file; replaced by `curated-unlock-schedules` 2026-11-18 |
| Phase 01 identity-probe rows | the five probe hosts | approved at Phase 01 Step G | collect | Phase 01 report | `phase-01-identity_REPORT_16-11-26.md` | probe v2's added endpoints on the same hosts are covered by the 17-11-26 approval of the probe fix and the perp rule |
| `coingecko-supply` widened to row 1 of section 16 (label "CoinGecko markets") | `api.coingecko.com` | approved by owner 19-11-26 | collect, retain, display; `retain_raw` no | 2026-11-19 | this REF section 16 (owner decision 19-11-26) | hourly `/coins/markets`; the id is kept so the 17-11-26 record and the Stage 1 pins stay valid; replaces the 17-11-26 row's "display asked at Stage 2" |
| `coingecko-tickers`, `coingecko-derivatives`, `coingecko-coin-profile`, `coingecko-market-chart`, `coingecko-global`, `coingecko-categories`, `coingecko-treasury` | `api.coingecko.com` | approved by owner 19-11-26 | collect, retain, display; `retain_raw` no | 2026-11-19 | this REF section 16 (owner decision 19-11-26) | rows 2-8 of section 16; each written into `sources.json` by its owning phase (section 16.5) |
| binance-usdm-activity, bybit-activity, hyperliquid-activity | fapi.binance.com, api.bybit.com, api.hyperliquid.xyz | pending; not built by Phase 04 | - | 2026-11-29 (owner, Q-P04-1 = A) | phase-04-pair_PLAN_16-11-26.md | per-venue activity comes from Phase 02 bars and CoinGecko rows 2 and 3 ("No new data collectors, no new exchange limits"); a later phase may propose these sources again with its own measure-by-source table, approvals and shares |

Read-only research on a candidate (reading documentation and terms pages) may proceed at each phase's RESEARCH step. Calling a candidate's data endpoint, keeping its data or showing it needs the approval.

## 7. Shared selection (PROPOSED; SPEC outcomes 7, 8, 12)

File: `web/lib/pair-trading/selection.ts` (Phase 01). State lives in the URL query so every view and a reload agree.

| Param | Values | First used |
|---|---|---|
| `long`, `short` | universe symbol, upper case; must differ; a symbol not in the universe is dropped with a visible note | 01 |
| `narr` | comma list of narrative ids plus `unassigned` | 01 |
| `anchor` | `day` \| `week` \| `month` \| `bars:<N>` \| ISO-8601 UTC instant | 03 |
| `tf` | `1m` \| `5m` \| `15m` \| `1h` \| `4h` \| `1d` | 03 |
| `mode` | `usd` \| `btc` | 03 |
| `wl` | long weight, 0 < wl < 1, default 0.5 (short weight = 1 - wl) | 04 |
| `n` | gross dollar notional for the fixed-amount result, a positive number, default 1000, editable on the Pair view | 04 |
| `chart` | `returns` (default) \| `co-movement`: the Screen chart tab (CR-CM-1) | 03 |
| `cm` | `<tf>-<window>` with `tf` in `1h`, `4h`, `1d` and `window` in `7d`, `30d`, `90d`, default `1h-30d`; `1d-7d` is refused (section 17.2). Shared by the co-movement tab, columns, drawer highlight and Pair context (CR-CM-1) | 03 |

Interface: `parseSelection(searchParams) -> Selection`, `serializeSelection(Selection) -> string`, `usePairSelection()`. Phase 01 implements and tests all parsing, and renders controls only for `long`, `short`, `narr`. Phases 03 and 04 render their own controls through the same hook. The server re-validates every parameter (422 on a bad value).

## 8. Bars (PROPOSED; AC-4..AC-8, AC-18, C-10, C-11)

Owner: Phase 02. Readers: 03, 04, 06 (average volume), 08. Every comparative figure in the section is computed from US-dollar prices (section 8.6); native-quote prices are stored, never compared across quotes.

### 8.1 Store

- Separate namespace `cache/pair_trading/bars/`. The screener files under `cache/ohlcv/` and `cache.Timeframe` are not widened or rewritten.
- New literal `BarInterval = Literal["1m","5m","15m","1h","4h","1d"]` in `api/models/pair_trading/common.py` (Phase 01).
- One series = one `(coin_id, source_id, market)`. A series is never completed from another venue. Source gaps stay gaps.
- Row: `ts_open` (UTC, exact grid), `open, high, low, close` (native quote per one coin, multiplier applied), `volume_base`, `volume_quote | null`, `trade_count | null`, `taker_buy_base | null`, `source_id`, `market`, `quote`, `fetched_at`. Only completed bars are stored. Prices are stored in the native quote exactly as collected; conversion happens at read time so a corrected conversion series never rewrites collected bars.
- Conversion series are stored the same way under `cache/pair_trading/bars/` as their own series (for example the USDT/USD market of the approved conversion source), with identity rows in `identity.json` like any other market.
- Writes are atomic (temp + `os.replace`, existing `cache._atomic_to_parquet` pattern); reads go through a UTC-pinned connection (`cache._connect` pattern). At least one test writes and reads back across the Parquet/DuckDB boundary.

### 8.2 Timeframes and retention (D-PT-4 answered: option A, owner 2026-11-17)

| Interval | Obtained | Retention |
|---|---|---|
| 1m | fetched | 31 days, grown forward where no backfill exists |
| 5m | derived from 1m | 31 days |
| 15m | fetched | 90 days |
| 1h | fetched | 2 years |
| 4h | derived from 1h | same as 1h |
| 1d | fetched | all available |

A derived bar exists only when every constituent bar exists. This exceeds the north-star "about 200 bars" note. The owner chose this table on 2026-11-17 (1m 31 days, 15m 90 days, 1h 2 years, 1d all; 5m and 4h are derived and follow 1m and 1h). The entry in `process/context/decisions.md` is still to be written by the Master Planner, not by a phase worker.

### 8.3 Reader interface

```python
# api/data/pair_trading/bar_store.py  (Phase 02)
def read_bars(coin_id: str, interval: BarInterval, start: pd.Timestamp, end: pd.Timestamp,
              *, source_id: str | None = None, now: datetime | None = None) -> BarSeries          # native quote
def read_usd_bars(coin_id: str, interval: BarInterval, start: pd.Timestamp, end: pd.Timestamp,
                  *, source_id: str | None = None, now: datetime | None = None) -> UsdBarSeries   # section 8.6
def read_usd_bars_many(coin_ids: list[str], interval: BarInterval, start, end, *, now=None) -> dict[str, UsdBarSeries]   # same result per id as read_usd_bars; one registry load, one connection, one read per conversion series (Phase 03, CR-P03-5)
def read_usd_markets_many(keys: list[tuple[str, str, str]], interval: BarInterval, start, end, *, now=None) -> dict[tuple[str, str, str], UsdBarSeries]   # (coin_id, source_id, market) keys; same result per key as read_usd_bars for that market; one registry load, one connection, one read per conversion series (Phase 04, CR-P04-3)
# BarSeries: frame (rows above), state: ValueState, prov: Provenance, market: Market,
#            gaps: list[tuple[pd.Timestamp, pd.Timestamp]], first_bar: pd.Timestamp | None
# UsdBarSeries: frame with open_usd, close_usd, volume_usd (null where the conversion bar is
#            missing), conversion_gaps, prov incl. fx_source_id; same gaps and first_bar
def primary_series(coin_id: str, interval: BarInterval) -> tuple[str, str] | None   # (source_id, market)
def coverage(interval: BarInterval) -> dict[str, SeriesCoverage]
# coin_id in read_bars / read_usd_bars / primary_series may also be a reference id from
# identity.json `references` (section 5 rule 8): `btc-reference`, `usdt-usd`, `usdc-usd`.
# `btc-reference` has no series of its own (CR-PT-02-6): each of its markets resolves to the universe
# coin series with the same (source_id, market) (today `bitcoin`); no matching coin series -> state
# `not-collected-yet`, no request. `usdt-usd` / `usdc-usd` read their own conversion series.
```

`gaps` are computed on the fixed grid between `first_bar` and the newest completed bar. Readers never fill, carry or interpolate, for price bars and for conversion bars alike.

### 8.4 Anchor, alignment and late start (frozen formulas)

- Grid: bar opens at multiples of the interval from the UTC epoch. `day` = 00:00 UTC today; `week` = Monday 00:00 UTC (matches EXISTING `ccxt_adapter.WEEK_ANCHOR = "W-MON"`); `month` = first day 00:00 UTC; `bars:N` = open of the N-th most recent completed bar on the clock grid (not per coin); a custom instant is rounded up to the grid.
- All prices below are US-dollar prices from `read_usd_bars` (section 8.6). Baseline `P0` = `open_usd` of the bar whose `ts_open` equals the anchor instant. The point at the anchor is 0 by construction. Later points sit at each bar's close time: `r_t = close_usd_t / P0 - 1`. A bar whose conversion is missing is a gap in the line (`conversion-unavailable`), never a peg assumption.
- **Late start (AC-5).** A coin is "started after anchor" only when its market has a confirmed `listing_start` (basis not `unknown`) that is provably later than the anchor **and** its first collected bar opens no later than one day after the listing. Then `P0` = `open_usd` of its own first bar, it is flagged `own_start` with the date, and it is listed apart from same-period figures.
  - "Provably later" (CR-PT-03-1): with `listing_start.at` (an instant), later means `at > anchor`. With a date only, later means the listing date is after the anchor's UTC date, **or** the listing date equals the anchor's UTC date and the anchor is exactly 00:00 UTC of that date (the coin listed some time that day and there is no bar at 00:00). A date-only listing on the anchor's own date with a mid-day anchor cannot be proven either way and is `anchor-not-covered`.
  - Boundary cases to seed: listing date after the anchor date (late start); listing date equal to the anchor date with a `day` anchor (late start); listing date equal to the anchor date with a mid-day custom anchor and no `at` (`anchor-not-covered`); the same with `at` after the anchor (late start); listing date before the anchor date with no bar at the anchor (`anchor-not-covered`).
- **Missing anchor.** If there is no bar at the anchor and the late-start rule does not hold (listing date unknown, or earlier than the anchor, or the store simply began later), the coin's state is `anchor-not-covered` with the first collected bar time shown. It is not rebased, not drawn, and never labelled a late listing. It counts as unavailable. If the native bar exists at the anchor but its conversion bar does not, the state is `conversion-unavailable`.
- `mode=usd`: the US-dollar return above.
- `mode=btc`: `r_rel_t = (1 + r_coin_t) / (1 + r_btc_t) - 1`, both returns from aligned US-dollar prices on bars present in both series. Shortcut allowed only where it is exactly equal: when the coin's series and the BTC series have the same native quote, `(P_c,t * C_t / (P_c,0 * C_0)) / (P_b,t * C_t / (P_b,0 * C_0)) = (P_c,t / P_c,0) / (P_b,t / P_b,0)`, so the conversion cancels and native prices may be used without conversion bars. A test proves the shortcut equals the converted path on a fixture with a conversion rate that moves. With different quotes there is no shortcut. The BTC series is `btc-reference`, read from the matching universe coin's series folder (section 5 rule 8, CR-PT-02-6); when no coin series matches, `mode=btc` figures read `not-collected-yet` for the reference, never a second fetch.

### 8.5 Pair formulas (frozen; AC-6, AC-7, C-4)

All prices are US-dollar prices (section 8.6). On bars where both legs have a US-dollar bar (inner join on `ts_open`; a bar missing on either leg, or missing its conversion, is a gap with its real start and end times):

- Ratio `R_t = close_usd_L,t / close_usd_S,t`; baseline `R_0 = open_usd_L / open_usd_S` at the anchor bar (both legs must have it, else the pair is `anchor-not-covered` or `conversion-unavailable`). When both legs share one native quote the conversion cancels exactly and the native ratio is used; with different quotes both legs are converted. USDT and USDC prices are never divided by each other directly.
- Ratio change `= R_t / R_0 - 1`.
- Leg changes in US dollars: `r_L = close_usd_L,t / open_usd_L,0 - 1`, `r_S = close_usd_S,t / open_usd_S,0 - 1`.
- Fixed dollar amounts: with gross dollar notional `N` (selection parameter `n`, default 1000 US dollars, shown and editable; CR-PT-04-1) split `w_L`, `w_S` (`w_L + w_S = 1`, default 0.5 / 0.5), result `= N * (w_L * r_L - w_S * r_S)` dollars, shown also as the fraction `w_L * r_L - w_S * r_S` of `N`. Both are always returned; the dollar figure is never left out, because the SPEC asks for the result as fixed dollar amounts. Labelled "before fees, funding, borrowing and slippage".
- These are three separately named fields. The ratio is never labelled profit or loss.
- Worked check, one quote (conversion cancels for the ratio; rates constant at 1 for the legs): L 100 -> 120 (`r_L` 0.20), S 50 -> 45 (`r_S` -0.10): ratio change 2.0 -> 2.6667 = +33.33%; 50/50 result +15.00%; 70/30 result +17.00%.
- Worked check, two quotes: L in USDT 100 -> 120 with USDT/USD 1.000 -> 0.999 gives US dollars 100.00 -> 119.88, `r_L` = +19.880%. S in USDC 50 -> 45 with USDC/USD 1.000 -> 1.001 gives 50.000 -> 45.045, `r_S` = -9.910%. Ratio 2.0000 -> 2.6613 = +33.067%. 50/50 result +14.895% of `N`; 70/30 result +16.889% of `N`. The unconverted figures (+33.33%, +15.00%, +17.00%) are wrong for this case and a test asserts the converted ones.

### 8.6 Quote to US-dollar conversion (frozen rule; PREREQ P-PT-FX for Phase 02)

- `quote == "USD"`: factor exactly 1, no series, `fx_source_id` null.
- Any other quote (USDT, USDC, ...): `open_usd = open * fx_open` and `close_usd = close * fx_close`, where `fx_open`, `fx_close` are the open and close of the verified `<quote>/USD` conversion bar with the **same interval and the same `ts_open`**. `volume_usd = volume_quote * fx_close` of that bar. No peg is assumed and no nearby, earlier or daily rate is substituted for a missing bar.
- A missing conversion bar makes that bar's US-dollar values null with state `conversion-unavailable`; figures that need it are gaps or `unavailable-input`.
- Derived intervals: 5m and 4h conversion bars are derived from 1m and 1h conversion bars by the same all-constituents rule as price bars.
- The conversion series is a source like any other: identity row, approval, staleness, source status, and its provenance (`fx_source_id`, `fx_observed_at`) on every converted value.
- P-PT-FX (before Phase 02 EXECUTE): for every non-USD quote used by an approved bar source, a conversion source is validated at research (a real US-dollar market for that quote, documented endpoint, history depth and interval coverage measured, terms read) and approved by the owner. Until then that quote's coins have native bars collected but every US-dollar figure reads `conversion-unavailable`; Phase 02 cannot reach VERIFIED in that state. Answered 2026-11-17: Bitstamp `usdtusd` and `usdcusd`. A one-time probe that keeps no data first measures, per pair, the share of 1m bars with trades over the last 7 days. A quote at 90% or more uses Bitstamp; a quote under 90% uses Kraken. A minute with no trade is `conversion-unavailable`; no earlier rate is carried and no peg is assumed. The choice per quote is validated when the probe result is recorded (Phase 02 Step D0).
- A figure named `*_usd` anywhere in the section is produced by this rule or comes from a source that states the value in US dollars itself, with that source named.
- Fixtures every bar-reading phase must include: one USD-quoted coin, one USDT-quoted coin, one USDC-quoted coin, conversion bars that differ from 1 and move, and one missing conversion bar.

## 9. Venue budget protocol (PROPOSED; C-10)

Owner: Phase 02, as its first checklist step so later phases can use it. File `api/data/pair_trading/budget.py`.

```python
def acquire(host: str, weight: int, *, caller: str, timeout_s: float) -> Grant | Refused
def report(host: str, *, used_weight_header: int | None, status: int) -> None
def snapshot() -> dict[str, HostBudget]     # for GET /collection
```

- File-backed ledger under `cache/pair_trading/_budget/<host>.json` with a lock file, so separate processes on the same PC that import this module share one count per host.
- **Coordination scope, stated honestly.** The ledger covers only callers that import it. It does not see: the screener's `ccxt_adapter` (Hyperliquid), `spot_volume` and `exchange_volume` (Binance), the perp lane's hourly job, the attention collector, API instances started from other worktrees, GitHub runners (different IP), or any other machine. Per-IP limits are shared with all of them.
- Therefore each host has a configured **share** of the documented limit, with the remainder left as headroom. The share is set from a caller inventory (P-PT-INV, below) and approved by the owner. Only Binance sends an IP-wide used-weight header (`X-MBX-USED-WEIGHT-1M`, observed 15-11-26). `report()` treats it as the IP-wide truth and slows down. Bybit's `X-Bapi-Limit-Status` counts per account and endpoint, not per IP, and Hyperliquid and Bitstamp document no such header, so for those hosts the ledger knows only its own count (Phase 02 research 17-11-26). A 429 or 418 (Bybit: 403 "access too frequent") halts that host for a back-off period for every caller of the ledger. Back-off lengths (R-3, 18-11-26): 429 -> 60 s; 403 -> 600 s; 418 -> 3,600 s, doubling on each repeat up to 3 days. Each host's window uses its own documented length (Bybit 5 s, Bitstamp 600 s, others 60 s).
- **Share file (CR-05-1).** Shares live in one reviewed data file, `api/data/pair_trading/budget_shares.json`, which `budget.py` reads; the ledger logic never holds a host table of its own. Shape: `{"as_of": "YYYY-MM-DD", "hosts": {"<host>": {"documented_limit": int, "unit": "weight | requests", "window_seconds": int, "share": int, "limit_ref": "<documentation url>", "added_by": "<phase>", "approval_ref": "<phase report path>", "approved_on": "YYYY-MM-DD"}}}`. A host with no row is refused (fail closed). The file is a shared entry file (section 3): Phase 02 creates it with its own hosts; a later phase that calls a venue host without a row adds that one row while it holds the file, after writing the caller inventory for that host in its own phase report (the P-PT-INV columns) and recording the owner's approval of the share. A host already in the file is used at its approved share by every ledger caller; changing an existing row's `share` needs a new owner approval, recorded in that row's `approval_ref` and `approved_on` by the phase holding the file, with the earlier value kept in that phase's report. No registration hook, no per-phase share file, no plugin mechanism.
- Documented limits, re-read 17-11-26 by Phase 02 research (sources in the Phase 02 plan):
  - Hyperliquid REST: 1,200 weight/min per IP; most `info` requests weigh 20; `candleSnapshot` adds 1 per 60 items returned.
  - Binance spot: 6,000 weight/min per IP; klines weigh 2.
  - Binance USD-M: 2,400 weight/min per IP.
  - Bybit: 600 requests per 5 s per IP; a 403 "access too frequent" means stop for at least 10 minutes.
  - Bitstamp: 400 requests/s and 10,000 requests per 10 minutes.
- P-PT-INV (answered 2026-11-17). The full inventory with weights is in the Phase 02 plan (rows C1-C13). Callers that share the PC's public IP:
  - **C1** screener refresh worker (`refresh_worker` -> `ccxt_adapter`): `api.hyperliquid.xyz`, every 900 s.
  - **C2** request-time chart fetches (`ccxt_adapter`, fallbacks gate, mexc, kucoin, bitfinex, bigone): `api.hyperliquid.xyz`.
  - **C3** equities fallback (`equities_refresh` -> `equities_fallback`): `api.hyperliquid.xyz`, daily.
  - **C4** symbol index (`symbol_index.py`): `api.hyperliquid.xyz`, `api.coingecko.com` `/coins/list` (keyless, so it does not count against the Demo key's monthly allowance [INFERENCE from the key-based count]), gate, mexc, kucoin; daily.
  - **C5** spot volume worker (`spot_volume_refresh` -> `attention/spot_volume.py`): `api.binance.com`, `api.exchange.coinbase.com`, `api.kraken.com`, DefiLlama; daily 00:40 UTC. Also `attention/exchange_volume.py` (`ccxt.binance`).
  - **C6** perp S1 snapshot: `api.hyperliquid.xyz`, hourly at :55.
  - **C7** perp S2 jobs (not authorized; not running): `fapi.binance.com`, `api.bybit.com`, `api.hyperliquid.xyz`, `data.binance.vision`.
  - **C8** Phase 01 identity probe and its v2 (owner-run): all five probe hosts. Since owner decision O-19 (2026-11-21) the Phase 02 weekly identity probe's verification calls to `fapi.binance.com` and `api.hyperliquid.xyz` go through `budget.acquire` on their own shares (table below), and its `api.binance.com` and `api.bybit.com` calls go through the ledger on the existing shares of those hosts.
  - **C13** the Phase 02 collector.
  - **C14** this program's CoinGecko Demo-key callers (section 16 rows 1-9): `api.coingecko.com`, all through `budget.acquire` with the section 16 caps.
  - The attention collector (`api/data/attention_collector.py` -> `attention_pc_refresh`) calls X and Reddit only, no exchange host (read 17-11-26).
  - GitHub runners (C9-C12: attention refresh, narrative snapshot, pairs refresh, CoinGecko jobs) use other IPs.

  The owner answered U1-U6 on 2026-11-17: "Only the deployed site API, the attention collector and the perps collector on this PC. No VPN or exit node." So:
  - One API process runs C1-C5.
  - `mysite-feeder`, a home server and other devices do not call these hosts from this IP.
  - The public IP is the PC's own.
  - Perp S2 is not running. When it is authorized, it uses the headroom left outside the shares.

  Approved shares (owner, 2026-11-17; written by Phase 02 into `budget_shares.json`):

  | Host | Documented limit | Share |
  |---|---|---|
  | `api.binance.com` | 6,000 weight / 60 s | 1,200 weight / 60 s |
  | `api.bybit.com` | 600 requests / 5 s | 50 requests / 5 s |
  | `www.bitstamp.net` | 10,000 requests / 600 s | 600 requests / 600 s |
  | `api.coingecko.com` (Demo key, owner 19-11-26) | 100 requests / 60 s and 10,000 calls / calendar month | 50 requests / 60 s and 9,500 calls / UTC month (multi-window ledger, section 16) |
  | `fapi.binance.com` (owner 2026-11-21, O-19) | 2,400 weight / 60 s | 240 weight / 60 s, for the Phase 02 weekly identity probe's verification calls only |
  | `api.hyperliquid.xyz` (owner 2026-11-21, O-19) | 1,200 weight / 60 s | 120 weight / 60 s, for the Phase 02 weekly identity probe's verification calls only |
  | `status.kraken.com`, `status.coinbase.com`, `status.solana.com`, `status.base.org`, `status.arbitrum.io`, `status.optimism.io` (owner 2026-12-09, Q4; CR-P05-2) | 60 requests / 60 s each (Statuspage v2 1/s; Arbitrum/Optimism undocumented, same assumption) | 6 requests / 60 s each, `added_by` `05` |
  | `www.sec.gov` + `data.sec.gov` (owner 2026-12-09; CR-P05-12) | 10 requests / s shared pool = 600 / 60 s | 40 / 60 s + 20 / 60 s (sum 60 / 60 s), `added_by` `05` |
  | `www.federalreserve.gov`, `www.cftc.gov`, `www.bls.gov`, `www.ecb.europa.eu`, `github.com` (CR-P05-12) | undocumented; 1 request / s assumed = 60 / 60 s | 6 / 60 s each, `added_by` `05` |
  | `rekt.news` (CR-P05-12) | undocumented; 0.5 request / s assumed = 30 / 60 s | 3 / 60 s |
  | `api.gdeltproject.org` (CR-P05-12) | 1 request / 5 s = 12 / 60 s (API throttle text, probe) | 1 / 60 s |
  | `api.github.com` keyless (CR-P05-12) | 60 / 3600 s per IP | 6 / 3600 s |
  | `hub.snapshot.org` keyless (CR-P05-12) | 100 / 60 s | 10 / 60 s |

  O-19 (owner 2026-11-21) approves these two shares for the probe's identity verification reads only (perp rules 9 and 10, section 5); it changes no source's `collect`, `retain` or `display` scope and approves no perp bar collection. Phase 02 writes the two `budget_shares.json` rows. A later use of either host (perp bar sources, Phase 04 activity) needs its own owner approval; the earlier proposal for the perp bar sources (`fapi.binance.com` 480 weight / 60 s, `api.hyperliquid.xyz` 240 weight / 60 s) is still not approved. `api.kraken.com` has its own share from Phase 02 decision O-12 (10 requests / 60 s, 2026-11-20).
- Perp lane: no agreement exists and none is invented. Both lanes want the forward-only Hyperliquid `metaAndAssetCtxs` snapshot. Phase 02 and Phase 04 plans must work with the perp lane absent (C-9) and must not read, write or lock anything under `cache/perp/`. A shared-collection agreement is an owner decision (D-PT-5); until then this program collects its own copy within its share.
- Phases 05 and 06: adapters that call a venue host (exchange announcements, margin borrow) call `budget.acquire`, so they wait for Phase 02, and each of their hosts needs a row in `budget_shares.json` (rule above). Since 19-11-26 every CoinGecko Demo-key call (section 16, including Phase 06 Stage 1's rows 1 and 4) also goes through `budget.acquire` for `api.coingecko.com`, so those steps wait for Phase 02. Phase 06 Stage 1's curated-file archive, page watcher and XRPL check and Phase 05's publisher feeds call no budgeted host.

Collector placement (D-PT-2, answered 2026-11-17: **B, separate process with its own Windows logon task**):

| Option | Shape | Trade-off |
|---|---|---|
| A in-API | worker started in `lifespan` like `spot_volume_refresh` | not chosen, not built |
| B separate process (chosen) | `python -m api.data.pair_trading.collector`, own launcher under `deploy/pair-trading/` with its own Windows scheduled task at logon, heartbeat file like `attention_collector` | survives API restarts; one more scheduled task, registered by the owner |

The collector core (`run_once`, `run_forever`, injectable clock, fetch and sleep) is independent of FastAPI in both options. Phases 05 and 06 use their own one-shot scripts run by the host scheduler (precedent: `api/scripts/snapshot_liqtide.py` exit-code contract), so they do not depend on this decision.

## 10. Endpoints and models (PROPOSED)

All `GET`, all read from the store only (no provider call inside a request), all responses carry `generated_at` and `sources`. Per API module id (section 2): models in `api/models/pair_trading/<id>.py`, routers in `api/routers/pair_trading/<id>.py`, web types in `web/lib/types/pair-trading/<id>.ts`, clients in `web/lib/api/pair-trading/<id>.ts`. A module having its own files does not give it a tab.

| Phase | Path | Returns (main fields) |
|---|---|---|
| 01 | `/section` | `universe_as_of`, `eligible_count`, `sources` |
| 01 | `/universe` | `as_of`, `narratives_as_of`, `count`, `coins[]: {coin_id, symbol, name, market_cap_rank, narratives[], primary_narrative, unassigned: bool, price_source: Sourced[str], markets[]: {source_id, label, kind, state: ValueState, market, quote, multiplier}, lineage[]}`, `narratives[]: {id, name, count}`, `coverage_by_source[]`, `parity: {narrative_eligible_count, match: bool}` |
| 01 | `/identity?symbol=` | one coin's full registry rows with evidence, listing start and lineage |
| 02 | `/collection` | per source and interval: coins covered, first and last bar, gap count, conversion coverage per quote, last sweep, budget use and share, collector state (shown in the status panel) |
| 03 | `/screen?anchor=&tf=&mode=&narr=` | shared `times[]`, `lines[]: {coin_id, symbol, values[] (null = gap), state, reason, quote, source_id, market, fx_source_id, own_start, first_bar, unavailable_since, observed_at, is_btc_reference}` (`is_btc_reference` as on `CoMoveRow`, section 17.4: true only for the line whose series is the `btc-reference` series; the web draws that line as the dashed BTC reference line without hard-coding a coin id), `list[]` (same-period) and `own_start_list[]`, `coverage: Coverage, unavailable_by_state, universe_as_of`, `anchor_resolved` |
| 03 | `/screen/co-movement?tf=&window=&narr=&with=`, `/screen/co-movement/grid?symbol=` | section 17.4: per coin `corr_btc` with 95% range, 7d and 90d context, change vs 90d, beta, residual and ratio volatility, rolling 30-day line, bars used and expected; BTC's own 7d and 90d volatility; `coverage` |
| 04 | `/pair?long=&short=&anchor=&tf=&wl=&n=` | `anchor_resolved`, `tf`, `wl`, `n`, `ratio: {times[], values[], gaps[]}` (`values[0]` = `R_0` from the anchor opens when both legs have the anchor bar, else null; later values at bar closes), `inset: {tf: "15m", times[], values[], gaps[]}` (ratio levels over the last 48 hours), `legs: {long, short}` (each: `symbol`, `coin_id`, `source_id`, `market`, `quote`, `fx_source_id`, `first_bar`, `baseline_state`, `p0_usd`, `last_usd`, `changes[]`), `ratio_change`, `fixed_amount_result_usd` (for notional `n`, echoed back), `fixed_amount_result_fraction` (+ label text key), `long_change`, `short_change`, each `Sourced`; `long_change` / `short_change` carry their leg's provenance, the ratio and fixed-amount figures the provenance of the leg whose newest used bar is older, with both series named in `source_label` (REF 4 has one `prov` per value) |
| 04 | `/pair/activity?long=&short=` | per leg `rows[]` and `other_coingecko_tickers[]`; each row `row_kind` (`venue-bars` \| `coingecko-ticker` \| `coingecko-derivative`), `venue`, `market`, `label`, `source_id`, and `last_close_usd`, `volume`, `buyer_initiated_volume`, `seller_initiated_volume`, `open_interest`, `funding_rate`, `perp_spot_gap`, `spread`, `depth_up_usd`, `depth_down_usd`, each `Sourced` (a measure that does not apply to the row kind is `not-covered`); `venue-bars` rows are the leg's verified spot markets (every quote) with 24 h figures from the last 24 completed 1h bars (all 24 required; buyer-initiated = Binance taker-buy base volume, seller-initiated = base volume minus it, in coins); directly under each `venue-bars` row its "<venue> via CoinGecko" `coingecko-ticker` row (spread, depth ±2%, dated; owner 2026-11-29, Q-P04-2); `coingecko-derivative` rows attach to verified perp markets (funding, open interest, basis); `perp_spot_gap` on them is CoinGecko's `basis` as stated (owner 2026-11-29, Q-P04-1); nothing is merged and no cross-venue total field exists |
| 04 | `/pair/context?long=&short=&tf=&window=&wl=` | co-movement of the legs and each leg against BTC with window and bar count; `not-enough-history`; extended by section 17.4: each leg's beta and residual volatility, the pair's trailing 30-day spread volatility, BTC exposure at split `wl` |
| 05 | `/headlines?coin=&lane=&since=&hide_roundups=` | section 11.1 (shown in the side lane; reused by the Pair evidence panel) |
| 06 | `/supply/unlocks?coin=`, `/supply/unlocks/revisions?coin=`, `/supply/evidence?coin=`, `/supply/coverage` | section 12 (shown in the coin drawer, then in the Pair evidence panel and the Timeline) |
| 07 | `/timeline?start=&end=&long=&short=&narr=&kinds=`, `/evidence?long=&short=` | section 11.4. `kinds` optional (subset of `EventRecord` kinds, default all; CR-P07-1); both responses carry `chart_health` (F-2). `/evidence` returns five per-leg blocks, each with a stated reason when empty: next unlocks, tagged headlines, other supply evidence, narrative, and `dated_events` (the SPEC's "catalyst strip for the two legs": the same composition as `/timeline` limited to the two legs, shown inside the evidence panel on the Pair view; no new view) |
| 08 | `/conditions?tf=` | dated numbers only, from US-dollar bars: BTC against its long moving average per interval (close, average, length, distance percent), share of universe above its own average, return dispersion, co-movement, relative volume, relative trade count, volatility, optional typical move next to a stated fee. No state name, no wording field. Shown as a strip on Screen and Pair. |
| 08 | `/conditions/market`, `/conditions/aggregate-prices` | section 16: CoinGecko global and category figures (rows 6, 7), dated and labelled "CoinGecko"; daily "CoinGecko aggregate" US-dollar price for `no-market-data-source` coins only (row 5). Not a bar and not an input to any other figure. |
| 09 | none | proof only |

Rules: symbols validated against the universe (404 unknown, 422 malformed, pattern like EXISTING `routers/pairs.py::_TICKER`); a sorted list is a plain sortable number column with no computed position or label field (C-7); `market_cap_rank` is the source's own market-value position from the universe snapshot, a fact about the list and the only rank-like field allowed; calculations are done once in `api/analytics/pair_trading/<id>.py` and never in TypeScript (C-10).

## 11. Headlines, governance, market-wide events, timeline (PROPOSED)

### 11.1 Headline item (Phase 05; AC-10..AC-12)

```python
class HeadlineItem(BaseModel):
    id: str                       # hash of the canonical link
    lane: Literal["publisher", "exchange-announcement"]
    publisher_id: str; publisher_label: str
    title: str = Field(json_schema_extra={"source_text": True})
    summary: str | None = Field(default=None, json_schema_extra={"source_text": True})  # feed excerpt only, capped; never article text
    url: str
    published_at: str; first_seen_at: str
    coins: list[HeadlineTag]      # {coin_id, symbol, rule, matched_text}
    story_id: str; other_source_count: int
    is_roundup: bool
    event_type: Literal["listing","delisting","caution-notice","deposit-withdrawal-suspension",
                        "token-migration","other"] | None      # exchange lane only, neutral
    scope: Literal["coin", "market-wide"]
```

- Tag rules, closed and visible: `source-tag`, `bracketed-ticker`, `cashtag`, `full-name`, `case-sensitive-ticker`. Ordinary-word names and tickers are tagged only by the stricter rules listed in a reviewed config; otherwise the item stays untagged.
- Per-coin state when the list is empty: `no-headlines-in-period` | `cannot-be-collected` | `source-unavailable`.
- No sentiment, importance or score field exists in the model, the store or the fixtures' projected output. A source-supplied score is dropped by the adapter allow-list and a test proves it never reaches disk.
- **Source text is not censored.** `title`, `summary` and `matched_text` are the publisher's words and may contain any word (including "bearish", "buying", "dump"). The no-verdict gate checks computed fields, field names, enum values and site copy; it skips fields marked `source_text` (section 13).
- Auto-refresh: the side lane polls on an interval, default 300 s, adjustable, and shows the last update time. Collection is a one-shot script run by the host scheduler (05b decides); Phase 05a collects through collector jobs (CR-P05-3).
- Phase 05a additions (CR-P05-4, CR-P05-5): lane `service-status`; source-text field `source_state`; response field `pair_scope: Literal["long-leg", "short-leg", "both-legs", "market-wide", "unrelated"] | None` (set only when `long` and `short` are given); `chart_health: ChartHealth | None = None`; retention 90 days rolling, metadata only, no body or summary from Bybit or status pages.
- Phase 05b additions (CR-P05-10, CR-P05-13): lanes `official` (SEC, Fed, CFTC, BLS, ECB) and `protocol` (GitHub releases and advisories, Snapshot); `publisher` = GDELT, rekt.news; `official` joins the market-wide lanes (an official item tagging no universe coin has `scope = market-wide`); `event_type` stays exchange-announcement only. Metadata only for every 05b source: `summary` None; no description, body, release notes or advisory text; source ratings (`severity`, scores, GDELT tone) dropped before storage.
- Accuracy evidence (AC-11): hand-labelled real-headline sample stored as a fixture with its date and size, owner confirms the labels once, zero wrong tags on ambiguous coins, measured correct and missed shares recorded in the phase report.

### 11.2 Governance votes (read by Phase 07 from Phase 05 data; AC-17; CR-P07-3, owner Q8 09-12-26)

- 05b (CR-P05-11, owner Q-B12 G-b, 09-12-26): the `snapshot-governance` row and the `hub.snapshot.org` budget row are held by Phase 05 (proposal titles in the `protocol` lane). Phase 07 reuses both for governance votes (no second row, no second share).
- Source (CR-P07-3): the Phase 05b stored Snapshot items (`headline_store.read(lane="protocol")`, `source_id == "snapshot-governance"`), metadata only: `title` (source text), `link`, `published_at` (creation), space id (source tag), `source_state`, `starts_at`, `ends_at`. Phase 07 builds no adapter, store, one-shot or scheduled task and makes no provider call. Choices, vote totals, scores and quorum are not stored and are not shown; no outcome is derived from `source_state` (shown verbatim as the source's state word).
- Coin-to-space map: reviewed file `api/data/pair_trading/governance_spaces.json` (owner Q8 09-12-26: `aave` -> `aave.eth`, `uniswap` -> `uniswapgovernance.eth`, `arbitrum` -> `arbitrumfoundation.eth`, the 05b space list Q-B4), each row with evidence; its space set equals `headlines_json.SPACES` and the `snapshot-governance` source tags in `headline_tag_rules.json` (test-pinned). No map row means "no governance source for this coin", a stated condition.
- Coverage: the covered span of the `governance-vote` kind runs from the later of the first successful `snapshot-governance` run and the 05b retention start (90 days) to the last successful run; the 05b query takes only the newest 50 proposals across the three spaces, so a period outside what was stored is "not covered", never "no event".
- A vote is an open period (`start`, `end`), with `announced_at` = creation time.
- Minimum for VERIFIED: real stored proposals for at least 3 universe coins with reviewed spaces (aave, uniswap and arbitrum: all three must be in the live universe and have a stored proposal), named in the phase report; otherwise the phase stays 🧪 TESTING and goes to the owner.

### 11.3 Market-wide dated events (collected by Phase 05, shown by Phase 07; AC-17)

- In-scope source: exchange-announcement items with `scope == "market-wide"` (an announcement not tied to one universe coin: venue-wide maintenance or trading halt, a network-wide deposit or withdrawal suspension, a multi-coin delisting batch). Phase 05 owns the collection, the classification rule and its tests; Phase 07 owns their timeline rows.
- Optional second source, only if the owner asks for it: an owner-reviewed dated list with a primary-source link per row. Macro, options-expiry, upgrade and airdrop calendars are SPEC research candidates and are not added without that request and a per-source approval. The default needs no owner decision.
- Minimum for VERIFIED: real market-wide rows from at least one approved announcement source visible on the owner's PC, plus the seeded scenario.

### 11.4 Event record (model owned by Phase 01, filled by 05, 06, 07)

```python
# api/models/pair_trading/events.py
class EventRecord(BaseModel):
    id: str
    kind: Literal["unlock", "listing", "delisting", "governance-vote", "market-wide"]
    coin_id: str | None                       # None = market-wide row
    date_precision: Literal["instant", "day", "month", "quarter"]
    start: str; end: str | None               # span for month/quarter precision and for vote periods
    announced_at: str | None; scheduled_for: str | None; observed_at: str | None
    size: Sourced[float] | None               # unlocks: printed number; drawn within fixed limits
    size_measure: str | None                  # which named measure `size` is
    revision: Literal["moved", "resized", "added", "removed"] | None
    prov: Provenance
```

Producers expose pure readers: Phase 05 `api/analytics/pair_trading/headlines.py :: announcement_events(coin_ids, start, end)`; Phase 06 `api/analytics/pair_trading/supply.py :: unlock_events(coin_ids, start, end)` and `schedule_coverage()`; Phase 07 `governance.py :: vote_events(...)`. Phase 07's timeline composes them and reports three counts: coins shown, coins with a schedule but nothing in range, coins with no schedule source. "No event in range" is claimed only for covered coins and dates. Kinds are told apart by shape, never by red or green.

Pinned for the composer (requests from the Phase 07 plan):

- **Ids.** An `EventRecord.id` from `announcement_events` equals the `HeadlineItem.id` of the announcement it came from. An `EventRecord.id` from `unlock_events` equals the `id` of that unlock event in `/supply/unlocks`. The Timeline looks up title, link and recipient label by that id; no second lookup contract exists.
- **Unlock coverage.** `supply.schedule_coverage() -> dict[coin_id, ScheduleCoverage]` with `state: Literal["has-schedule", "zero-events", "no-schedule-in-source"]`, `covered_from: str | None`, `covered_to: str | None` (the date span the archived schedule speaks for), and `prov`.
- **Announcement coverage.** Phase 05 exposes `headlines.announcement_coverage() -> dict[source_id, LaneCoverage]` with `first_collected_at`, `last_collected_at`, `state` (a `SourceStatus.state` value) and the collection gaps between them.
- **Governance coverage.** Phase 07's own `governance.vote_coverage()` has the same shape per coin with a reviewed space; a coin with no space row is "no governance source for this coin".
- "No event in range" is stated for a coin and kind only where the requested range lies inside that kind's covered span; outside it the row reads not covered, with the span shown.

## 12. Unlock archive, revisions and supply evidence (PROPOSED; Phase 06; AC-13..AC-16, C-11, C-17, C-18)

### 12.1 Daily archive (starts as soon as Phase 01 is VERIFIED and the source is approved; not blocked by chart work)

- One-shot `api/scripts/pair_trading_archive_supply.py` run daily by its own Windows scheduled task on the owner's PC, at 12:00 local time with "run as soon as possible after a missed start", so a PC that was off still archives that day when it starts (owner 2026-11-17); launcher under `deploy/pair-trading/`.
- Store `cache/pair_trading/supply/archive/<source_id>/<YYYY-MM-DD>/` (under `cache.CACHE_ROOT`, section 2), one folder per source and UTC run date, each with `runs/<run-time>.json` (format version, read or fetch time, outcome per member and, for a network source, HTTP `Last-Modified`, `ETag`, byte count and SHA-256 of each response body). No network source keeps a raw body (`retain_raw` no for every network source of this phase).
- Schedule source (owner 2026-11-18; umbrella B-11 resolved): the curated schedule file `api/data/pair_trading/unlock_schedules/<coin_id>.json` (one reviewed file per coin, CoinGecko id as file name, committed to git), read and validated by `api/data/pair_trading/unlock_schedules.py` (format 1, schema in the Phase 06 plan, design decision 16). Each event carries its project link (`source_url`, a page the project controls), `checked_at` and `reviewer`; each coin entry carries `status` (`has-schedule` | `continuous-emission` | `no-schedule-published` | `not-yet-researched`) and a `review` block. Only an entry the owner approved, whose content SHA-256 still matches the approved hash, is effective; anything else reads "awaiting review" and feeds no measure, revision or coverage state. The owner approves entries in batches with `api/scripts/pair_trading_unlock_review.py`. Archived as `curated-unlock-schedules/<date>/schedules/<coin_id>.json` (exact bytes of each coin file in the PC's checkout that day), `manifest.json` (per coin: file hash, status, review state, `effective`, validation problems; checkout commit if readable) and `universe.json`. The schema forbids unknown fields, so it is the allow-list. Rejected: DefiLlama emissions (2026-11-17); not pursued: Mobula (2026-11-18).
- Issuance stated as a rate (CR-P06-RATE, owner 2026-11-27): a coin whose project states its issuance as a percentage per year carries a `rate-based-issuance` row with the stated percentage, its stated rule and the date it was found, and no issuance token count; any token figure is calculated at read time from a dated base (a CoinGecko supply snapshot, or a base amount the project page states, quoted and dated) and labelled as calculated. Row shape, validation and the calculation: section 12.5.
- Cited-page watcher (owner 2026-11-18), `api/data/pair_trading/unlock_page_watch.py`, row `unlock-page-watch`: once a day each URL cited by effective entries, only on hosts in the row's approved `hosts` (the project domains of approved batches); robots per RFC 9309 (4xx = no restriction, 5xx or unreachable = all disallowed for that run), an honest fixed User-Agent; `HEAD`, else one `GET` whose body is fingerprinted and discarded (never written or logged); 401, 403, 429, 503 or a challenge marker = `refused`, no retry, no header change, no browser (D-16), and the host's other URLs wait for the next day; one request at a time per host, at least 10 s apart, at most 30 URLs per host per run. Kept per URL: status, `ETag`, `Last-Modified`, body hash, `hash_kind`, byte count, fetch time (`unlock-page-watch/<date>/pages.json`). A change against the newest earlier record goes to `review_needed.json` and to the source's status reason; the watcher never edits the curated file and is not shown on the site.
  - Body hash = visible-text fingerprint (owner 2026-11-28, CR-P06-WATCH-TEXT; reason: pages that look different on every visit raised a "changed" item daily). An HTML body is parsed; the contents of `script`, `style`, `noscript` and `template` elements and all comments are dropped; text nodes are kept in document order; whitespace is collapsed (every run of whitespace becomes one space, ends trimmed); the hash is SHA-256 of that text in UTF-8, `hash_kind` `"visible-text-v1"`. Another text type (`text/*`, JSON, XML, TOML) is hashed after the same whitespace collapse, also `"visible-text-v1"`. A non-text body is hashed as raw bytes, `hash_kind` `"raw-bytes"`. The body and the extracted text are never written or logged.
  - Decoding of a text body: the `Content-Type` charset when it names a known one (undecodable bytes replaced); otherwise a UTF-8 or UTF-16 byte-order mark, else strict UTF-8, else latin-1. latin-1 never fails and keeps distinct bytes distinct, so a text body always stays `"visible-text-v1"` and a change in its non-ASCII bytes still changes the hash; `"raw-bytes"` is used only for non-text types.
  - Baseline: a check is compared with the newest earlier record that carries a hash. Status-only records (`deferred`, `refused`, failed, or a HEAD-only `unchanged`) carry no hash and no `hash_kind` and are skipped. A GET whose `hash_kind` differs from that record's (a hashed record from before the switch has no `hash_kind` and counts as different) makes this check a baseline: no review item is raised, and the check counts as check 1 of the `content-varies-each-fetch` rule (a hash that changes on each of the first three checks with unchanged `ETag`/`Last-Modified`). A `content-varies-each-fetch` mark set before the switch does not carry over: after a `hash_kind` change the URL is hashed again and the count restarts at the baseline.
  - HEAD first, as before: unchanged `ETag`/`Last-Modified` on `HEAD` still mean `unchanged`, with no GET and no new hash. A baseline happens only on a GET whose `hash_kind` differs from the newest hashed record.
  - Status-class changes (Main's decision 2026-11-28, in line with the owner's noise reduction of the same day; implemented in `8fedce69`): a status-class change is judged only between completed checks: records with a real HTTP outcome (`fetched`, `changed`, `unchanged`, `metadata-changed`, `validators-changed`, `content-varies-each-fetch`, `not-watchable`, `http-status`, `too-large`, `redirected-off-host`, `too-many-redirects`). `refused`, `skipped-host-refused`, `deferred`, `failed`, `robots-disallowed`, `host-not-approved`, `source-not-approved` and `manual-recheck` records raise no status-changed item and are skipped when choosing the earlier status. A transient refusal therefore raises nothing; a real change such as 200 -> 404 or 404 -> 200 still does. Refusals keep their own handling (no retry, the host's other URLs skipped, the run flagged).
  - Run reason: the watcher records its run with `ok=True` and a reason that joins, with `"; "`, `"<n> cited pages changed: review needed"` (when there are review items) and the non-zero counts `"<n> refused, <n> failed, <n> robots-disallowed"` in that order; a clean run records an empty reason. Any refused, failed or robots-disallowed URL also flags the run (exit 2) and the reason is logged, so a page that keeps blocking the watcher stays visible every day. A success keeps its reason in the source status (T-P06-1, registry). The reason is in the status file and the log only; the API's `SourceStatus` and the web status panels do not carry it (backlog B-l).
  - Manual re-check list (owner 2026-11-28): the `unlock-page-watch` row of `sources.json` holds `manual_recheck`, a list of {`url`, `reason`, `decided_on`, `record_ref`}, validated when read. A listed URL that the watcher would otherwise check gets no request and a record with outcome `manual-recheck` (no status, hash or fetch time). It raises no review item, does not flag the run, is not counted in the status reason, and is skipped when choosing the earlier status. The URL stays cited in the curated entry, so the next curation batch re-checks it by hand. When the listing is removed, the URL's next check is a baseline: records older than its newest `manual-recheck` record are not compared (hash, status or validators). First listing: `https://whitebit.com/wbt` (its visible text carries a live price, volume and 24 h change). A listed URL is also never requested as a redirect target: a cited URL that redirects into a listed one gets a `manual-recheck` record (with its fetch time) and no request to the target.
- On-chain evidence (owner 2026-11-18: where a schedule is provable on chain, XRP escrow first), `api/data/pair_trading/onchain_xrpl_escrow.py`, row `xrpl-escrow`: JSON-RPC `account_objects` with `type: "escrow"` at the validated ledger, paged by `marker`, for the accounts named in the effective XRP entry (each from a Ripple-controlled page), on one public server the owner approves after Phase 06 Step S1-0.7 (candidate `xrplcluster.com`, free for non-commercial use). Projection: `index`, `Account`, `Destination`, `Amount` (XRP drops to XRP; a token amount is `not-xrp`), `FinishAfter` and `CancelAfter` (Ripple Epoch seconds + 946684800 to ISO UTC), ledger index and hash. The comparison with the curated XRP events (`matches`, `differs`, `no-onchain-counterpart`, `onchain-only`) feeds the review list. Evidence only: it never changes the curated schedule and revisions never come from it.
- First write for a date wins; a snapshot is never rewritten. A missed day is a recorded gap. Nothing archived is committed to git (local, gitignored; the owner backs it up) until a redistribution check is recorded; the curated file itself is committed reviewed content.
- Timestamps kept apart: read or fetch time, HTTP modification, the curator's `checked_at`, the owner's `approved_on`, revision first seen (archive date), supply timestamp, valuation timestamp.
- Also archived daily for the same reason: the eligible list with ids and ranks (from the Phase 01 universe, no provider call), and the supply inputs below. Price inputs are not archived here: `usd_value` reads Phase 02's daily bars and conversion bars (section 8.6), which are kept for all available history (8.2) and never rewritten.

Supply inputs for `pct_circulating` and `pct_max_supply` (CR-06-1; Phase 06 Stage 1 builds, Stage 2 reads):

- Source (chosen 2026-11-17; widened 19-11-26 to row 1 of section 16): candidate B, CoinGecko `GET /coins/markets` requested by CoinGecko id list, row `coingecko-supply`, approved for `collect`, `retain` and (19-11-26) `display`; `retain_raw` = no. Candidate A is dropped with the emissions source. The adapter is `api/data/pair_trading/supply_inputs_coingecko.py`, run hourly as a collector job (section 16.5); the daily one-shot archives its supply projection as the member `supply_inputs.json` under `cache/pair_trading/supply/archive/coingecko-supply/<YYYY-MM-DD>/` through the same first-write-wins writer.
- Identity: rows are keyed by the CoinGecko id of the universe snapshot (accepting `alt_ids` from `identity.json`), never by ticker. A coin the source does not return reads `missing` for that day. Where the identity registry records a redenomination without a `ratio`, a supply figure is not paired with schedule tokens of the other unit; the measure is `unavailable-input`.
- Fields and units (allow-list of the archived member): `circulating_supply` and `max_supply` in tokens (whole coins of that asset, `unit = "tokens"`), as the source states them; `total_supply` kept apart and never substituted for either. Row 1's price, market value and volume fields (section 16.1) live only in the section 16 store, are labelled CoinGecko aggregate values and never feed `usd_value`, so no second US-dollar path exists for the measures. `max_supply` stated as none gives `pct_max_supply` = `missing` with the reason "the source states no maximum supply".
- Time: `observed_at` = the source's own update time for that coin (ISO-8601 UTC), `fetched_at` = fetch time, archive date = UTC fetch date; the three are kept apart. A measure uses the newest archived supply snapshot dated on or before its computation date, never a later one and never an interpolated value; that snapshot's `observed_at` is the measure's `prov.observed_at`, and a snapshot older than the source's `stale_after_seconds` makes the measure `stale`, shown with its date.
- Calls (changed 19-11-26, section 16): the hourly row-1 job of section 16 is the only `/coins/markets` caller; the daily one-shot archives, as `supply_inputs.json`, the supply projection of the newest row-1 snapshot fetched at or before the run (no extra call; a snapshot older than 24 h is archived as failed with its age). Every call goes through `budget.acquire("api.coingecko.com", ...)` (section 9) and stops at the first 429.
- Storage of the CoinGecko member (owner 2026-11-20, O-CG-STORE and O-CG-ENC; section 16.4): `supply_inputs.json` is dated history (kept, never refreshed or rewritten), each record stamped with its UTC date and the label "via CoinGecko", and written and read only through `coingecko_store.py`, so it is encrypted at rest with Windows DPAPI (per-user scope) like every stored CoinGecko response value. A member that fails to decrypt reads `source-unavailable` with the reason `stored CoinGecko file unreadable` (section 16.3), never 0 and never `missing`.
- Key (owner 2026-11-17): a free CoinGecko Demo key, created by the owner and set only in the private environment on the PC as `PAIR_TRADING_COINGECKO_DEMO_KEY` (section 14). The adapter reads it at call time and sends it as CoinGecko documents for Demo keys. It never logs, archives, commits or echoes the key. With the variable unset, nothing is requested and that day's supply snapshot is recorded as failed with the reason "Demo key missing" (section 16.3). The row's `key_required` is `true`.
- Permission: until the chosen source is approved, nothing is requested and both measures read `unavailable-input` with the reason naming the unapproved input. Minimum for Phase 06 VERIFIED: approved supply inputs archived for the universe coins with an upcoming unlock; otherwise AC-13's real-data leg is BLOCKED and goes to the owner.

### 12.2 Revisions (AC-15)

Consecutive archived snapshots of a coin's effective entry are diffed by the entry's stable `event_id` (unique within the coin, kept when an event is corrected, never reused) into `moved` (date, precision or end changed), `resized` (tokens or yearly rate changed; both changed = one `moved` and one `resized`), `added` and `removed` records, each with the date the change was first seen and the earlier value kept, plus the later value's `checked_at`. The date first seen is the archive date of the first effective snapshot holding the change: the date it was found, not the date the project made it (owner 2026-11-18, AC-15). A missed day, or a day on which the entry was not effective, is skipped and noted. History before a coin's first effective snapshot is labelled "reconstructed from the schedule as published on <that date>" (SPEC outcome 27 wording).

Rate rows (section 12.5) are diffed by the same `event_id` rule: a changed `rate_percent`, `rate_base`, stated-rule number (`initial_rate_percent`, `yearly_change_percent`, `floor_rate_percent`) or `stated_base.amount` (including a `stated_base` added or removed) is one `resized` record with the earlier value kept; `valid_from` changes together with the value and gives no separate `moved` record; a change of quoted text or a date alone (`rate_text`, `rate_base_text`, `stated_rule.rule_text`, `stated_base.amount_text`, `stated_base.checked_at`) gives no revision record (the archived bytes keep it). A row never changes shape under the same `event_id`: an unlock row replaced by a rate row, or the reverse, takes a new id and is recorded as one `removed` and one `added` record.

### 12.3 Unlock payload (AC-13, AC-14)

Per event: `id` = `<coin_id>:<event_id>` (the same id as `EventRecord.id`, section 11.4), `kind` (`one-off` | `step-change` | `continuous-emission`, as stated in the curated file; null with `kind_text` quoted from the document when the document does not state the release shape, shown "as published" and counted as unclassified), date and precision, tokens, `recipient_label` (source text), `source_url`, `checked_at`, `schedule_recorded_on` (archive date of the snapshot used), flags `treasury_transfer` and `relocked` only where the project states them (with `flag_basis`, below), and four separately named `Sourced` measures: `pct_circulating`, `pct_max_supply`, `usd_value`, `usd_vs_average_daily_volume`. Continuous emission is a yearly rate (`tokens_per_year`, `start`, `end`), not events. Coverage for section 11.4 maps the effective entry: `has-schedule` to `has-schedule`; `continuous-emission` to `zero-events`; `no-schedule-published`, `not-yet-researched`, awaiting review and no file to `no-schedule-in-source`, which reads "no unlock schedule in the source" with the curation reason shown next to it (Phase 06's own coverage response carries the reason); each group is listed by name. No threshold, countdown or expected-move field, wording or colour.

Rate rows (section 12.5) are not unlock events: they give no `EventRecord`, no `unlock_events` row, no timeline size and none of the four measures above. They are shown as the stated rate with its quoted text, rule, `valid_from` and link, plus the calculated yearly figure of section 12.5 under its label. Coverage keeps the mapping above (`continuous-emission` -> `zero-events`).

Flags (owner 2026-11-18; replaces CR-06-2 and its `unlock_annotations.json`, which is withdrawn):

- Flags live in the curated event: `treasury_transfer` and `relocked` are `true` or `false` only with `flag_basis = "project-statement"` and `flag_source_url`; with no basis both are `None`, never `False` by default.
- `flag_source_url` must be a page controlled by the project (its own site, documentation, blog, governance forum post or governance proposal). A news article, an aggregator page or a SPEC research case (SPEC B3) is a lead, never the basis.
- A flag never changes tokens or dates; the owner approves it with the entry. `rate_basis` and other curator wording go through the word gate (section 13); `recipient_label` and `kind_text` are verbatim source text (`kind_text` in the closed source-text list is a pending request to the contract owner, 18-11-26).

US-dollar measures follow section 8.6:

- `usd_value` = tokens x a dated US-dollar price: the `close_usd` of the coin's daily bar for the stated price date, or a price from a source that states US dollars itself. Price, price date, price source and conversion source are shown.
- `usd_vs_average_daily_volume` = `usd_value` / mean daily `volume_usd` over a stated earlier window on one named venue, each day's quote volume converted with that same day's conversion bar. Every day of the window must have both a volume and a conversion bar; otherwise the measure is `unavailable-input` with the number of days missing. The window is never shortened silently. This measure therefore needs Phase 02's bars and conversion series.

### 12.4 Supply evidence families and real minimums (AC-16)

Each family is named for what is measured, shows its coverage list, and a coin outside coverage reads `not-covered`. Minimum for VERIFIED is real data from an approved source on the owner's PC for named universe coins; a family below its minimum is BLOCKED and goes to the owner, never passed as "unavailable". The minimum numbers are this plan's defaults; Phase 06 research may propose a better-evidenced number through the contract owner. The owner's DefiLlama rejections (2026-11-17, 2026-11-18) concern the emissions file and the paid API; the exchange-balance candidate on DefiLlama's documented free API is a separate source with its own approval question at Phase 06 Stage 2.

| Family | Candidate source | Proposed minimum |
|---|---|---|
| Share of supply staked, unstaking queue | not built: no approved source (owner 2026-12-08, Q9/Q14; CR-P06-2B) | none (not a Phase 06 exit condition) |
| Exchange-disclosed wallet balances, per exchange | not built: no approved source (owner 2026-12-08, Q10; CR-P06-2B) | none (not a Phase 06 exit condition) |
| Large transfers to or from labelled wallets | not built: no approved source (owner 2026-12-08; blocker B-4 closed as not built; CR-P06-2B) | none (not a Phase 06 exit condition) |
| Borrow rate and availability | Bybit `bybit-margin` (approved 2026-12-08); OKX rejected (terms 9.4) | 1 venue, 5 universe coins |
| Buyback or burn amounts with the source's method text | not built: no approved source (owner 2026-12-08; blocker B-5 closed as not built; CR-P06-2B) | none (not a Phase 06 exit condition) |

Words never used by the site for these: selling, buying, dumping, accumulation (source text fields excepted).

### 12.5 Issuance stated as a rate (CR-P06-RATE, owner 2026-11-27)

Owner decision 2026-11-27: a coin whose project states its issuance as a percentage per year (SOL, NEAR), and ETH, whose ethereum.org token figure (~620,500 ETH per year) rests on a stated assumption of 14M ETH staked that no longer holds, is recorded as the stated percentage, its stated rule and the date it was found. The curated file stores no issuance token count for such a row. Any token figure is calculated at read time and labelled as calculated: from a dated CoinGecko row-1 supply value (section 16), or, where the base is not total supply, from a base amount the same project page states, quoted and dated (owner addition 2026-11-27 for ETH: "Also store the staked total the same page states (44,188,630, quoted and dated), so a figure (≈1.10M ETH/yr) can be calculated and shown with its date").

Row shape. An event whose `kind` is `rate-based-issuance` has its own key set, in this order: `event_id`, `kind`, `valid_from`, `rate_percent`, `rate_text`, `rate_base`, `rate_base_text`, `rate_base_source_url`, `stated_rule`, `stated_base`, `recipient_label`, `recipient_label_source_url`, `source_url`, `source_published_on`, `checked_at`, `reviewer`. Unknown or missing keys are an error, as for every other row; the other event keys of the Phase 06 schema (`tokens`, `tokens_per_year`, `rate_basis`, `date`, `end`, flags, ...) are absent from a rate row. `stated_rule` is null or an object with keys `rule_text`, `initial_rate_percent`, `yearly_change_percent`, `floor_rate_percent`, `source_url`. `stated_base` is null or an object with keys `amount`, `amount_text`, `source_url`, `checked_at`. The file format stays 1: a file without a rate row keeps its bytes and its content hash, so every entry approved before this change stays effective.

Source text, one page per quote: `rate_text`, `rate_base_text`, `recipient_label`, `stated_rule.rule_text` and `stated_base.amount_text` hold only the page's own words. No curator text, no parenthetical, no attribution and no paraphrase goes inside them. Each quote's page is named by a URL field: `rate_text` by `source_url`; `rate_base_text` by `rate_base_source_url`; `recipient_label` by `recipient_label_source_url`; `rule_text` by `stated_rule.source_url`; `amount_text` by `stated_base.source_url`. A null `rate_base_source_url` or `recipient_label_source_url` means the row's `source_url`. Where the page states a figure only as a displayed value with its label (a stat card), the quote is the value and its label joined by one space in display order; nothing else is added, and the owner checks it in `show` (owner 2026-11-28, CR-P06-QUOTE; the ETH entry is unchanged).

| Field | Value | Rule |
|---|---|---|
| `rate_percent` | percent per year as the page states it, decimal string (`"5"`, `"1.5"`), or null | greater than 0 and at most 100 (`"100"` valid, `"100.0001"` invalid); `"0"`, a sign, an exponent, a `%`, spaces, thousands separators and a JSON number are invalid; null only when `stated_rule` is present (the page states a rule, not a current rate) |
| `rate_text` | the page's sentence stating the rate, verbatim | non-empty when `rate_percent` is set, null when it is null; source text |
| `rate_base` | `total-supply` \| `staked-supply` \| `as-stated` | what the percentage is a percentage of, as the page says; `as-stated` when the page names another base or none |
| `rate_base_text` | the page's words naming the base, verbatim | non-empty; source text |
| `rate_base_source_url` | null, or the https page `rate_base_text` is quoted from | null = the row's `source_url`; otherwise https on a host and path prefix in `project_domains` (same rule as every cited URL) |
| `stated_rule` | null, or the rule as the page states it | `rule_text` verbatim and non-empty (source text); `initial_rate_percent` and `floor_rate_percent` null or as `rate_percent`; `yearly_change_percent` null or a signed non-zero decimal string from -100 to 100 (the stated yearly change of the rate, for example `"-15"`); a number is filled only when the page states it, never derived; floor not above initial when both are stated; `rate_percent` not below a stated floor; `source_url` on `project_domains` |
| `valid_from` | `YYYY-MM-DD` | the date the curator found this rate stated: the `checked_at` of the curation that first recorded this value; not after `checked_at`; kept by a re-check that finds the same value, set to the new day when the value changes. It is not the date the project set the rate (that is `source_published_on`, or the rule text when the page states it) and not the AC-15 date, which stays the archive's first-seen date (section 12.2) |
| `stated_base` | null, or the base amount as the project page states it (for example the staked total next to a staking rate) | allowed only with `rate_base` `staked-supply` or `as-stated`; with `total-supply` it is a validator problem (one figure, one source: CoinGecko `total_supply`). `amount` a positive decimal string in whole tokens (`"44188630"`; `"0"`, a sign, an exponent, thousands separators, spaces and a JSON number are invalid); `amount_text` the page's words stating it, verbatim and non-empty (source text); `source_url` on `project_domains` (the rate's own page, or another project page cited here); `checked_at` `YYYY-MM-DD`, not after the run date, the day the curator read the amount on that page. Never filled from CoinGecko, an explorer or any other third party |
| `recipient_label` | recipients, verbatim, or null | null when the page names none; shown "recipients not stated" |
| `recipient_label_source_url` | null, or the https page `recipient_label` is quoted from | null = the row's `source_url`; otherwise https on `project_domains`; must be null when `recipient_label` is null |
| `source_url`, `source_published_on`, `checked_at`, `reviewer` | as on every other row | same rules (project domains, dates not after the run date) |

Status. `continuous-emission` admits open-ended `continuous-emission` rows, their `step-change` rate steps and `rate-based-issuance` rows, and needs at least one open-ended `continuous-emission` row or one rate row. `has-schedule` may also carry rate rows; a rate row does not meet its dated-event rule on its own. `no-schedule-published` and `not-yet-researched` have no rows. A page stating zero issuance is not a rate row (`"0"` is invalid): it is recorded in `checked_sources`. A `step-change` never refers to a rate row; a changed stated rate is an edit of that row (section 12.2). `event_id` is unique across both row shapes.

Calculated figure `issuance_per_year_calculated` (`Sourced[str]`, unit "tokens per year", exact decimal string, never stored in the curated file or the archive): `rate_percent` x base / 100, computed with `Decimal` in a local context with precision 100 and the `Inexact` trap set, so a result is never rounded silently (division by 100 is always exact; a product needing more than 100 digits raises and reads its named state); no rounding in the value; display rounding belongs to the rendering phase. Base, by `rate_base`: `total-supply` uses `total_supply` of the coin's record in the newest readable row-1 (`coingecko-supply`) snapshot, keyed by CoinGecko id or `alt_id`; `staked-supply` and `as-stated` use `stated_base.amount` when `stated_base` is present, and otherwise show no figure. No other value is ever substituted: not `circulating_supply` or `max_supply` for `total_supply`, not `total_supply` for a staked figure, not a CoinGecko value for a missing `stated_base`. The figure is computed only for a row of an effective entry.

| Condition (first match) | `state` | `value` | `reason` (exact text) |
|---|---|---|---|
| `rate_percent` null (rule only) | `unavailable-input` | None | `no current rate stated; the page states a rule` |
| `rate_base` = `staked-supply` or `as-stated` with `stated_base` present | `ok` (never `stale` for age: the shown date is the date of the statement, `stated_base.checked_at`, not a current-value date), or `unavailable-input` when the product needs more than 100 digits | the figure, or None | empty, or `calculated figure needs more than 100 digits` |
| `rate_base` = `staked-supply` without `stated_base` (the staking family is Stage 2, section 12.4) | `unavailable-input` | None | `no staked-supply figure stored` |
| `rate_base` = `as-stated` without `stated_base` | `unavailable-input` | None | `rate base not mapped to a stored supply figure` |
| no row-1 record for the coin, or no readable snapshot | `unavailable-input` | None | `no CoinGecko supply snapshot`, followed by `: <reason>` when the collector's last reason is known (section 16.3, for example `Demo key missing`, `stored CoinGecko file unreadable`) |
| `total_supply` null, unreadable or not greater than 0 | `unavailable-input` | None | `CoinGecko states no total_supply` |
| both `observed_at` and `fetched_at` null (this overrides `coingecko_store.age_state`, which returns `stale` when it has no timestamp; the store always writes `fetched_at`, so this guards a damaged record only) | `unavailable-input` | None | `no CoinGecko supply snapshot` |
| the exact product needs more than 100 digits (`Inexact` raised) | `unavailable-input` | None | `calculated figure needs more than 100 digits` |
| supply age at most 24 h | `ok` | the figure | empty |
| supply age above 24 h | `stale` | the figure, shown with its date | `CoinGecko value older than 24 h` |

Age is the read time minus the age timestamp: the record's `observed_at`, or `fetched_at` when `observed_at` is null (section 16.3: exactly 24 h 00 min 00 s is `ok`, 24 h + 1 s is `stale`). `prov` (required by the section 4 invariants whenever a value is set): `source_id` `coingecko-supply`, `source_label` "CoinGecko markets" (the row's label, section 16.1), `observed_at` = the age timestamp (`observed_at`, else `fetched_at`; never empty when a value is set), `fetched_at` = the record's `fetched_at`, `unit` "tokens per year". Label, exact text, shown wherever the figure is shown and never left off: `calculated from <rate_percent>% x <supply field> (via CoinGecko) on <date>`, with `rate_percent` as stated, the supply field's key name and the UTC date of the age timestamp, for example `calculated from 1.5% x total_supply (via CoinGecko) on 2026-11-27`. Next to it: `rate_text`, `rate_base_text`, the rule text, `valid_from` and the link.

Stated-base figure (`staked-supply` or `as-stated` with `stated_base`): `prov` `source_id` `curated-unlock-schedules`, `source_label` the `curated-unlock-schedules` row's label in `sources.json` (today "Curated unlock schedules (project documents)"), `observed_at` = `<stated_base.checked_at>T00:00:00Z` (the start of the UTC day the amount was read; never empty), `fetched_at` null, `unit` "tokens per year"; the CoinGecko 24 h rule does not apply. Label, exact text, never left off: `calculated from <rate_percent>% x <base name> <amount> as stated on <host> (checked <date>)`, with `rate_percent` and `amount` as stored, `<base name>` `staked supply` for `staked-supply` and `stated base` for `as-stated`, `<host>` the lower-cased host of `stated_base.source_url` and `<date>` `stated_base.checked_at`; for example `calculated from 2.5% x staked supply 44188630 as stated on ethereum.org (checked 2026-11-27)` = 1104715.75 tokens per year. Next to it: `rate_text`, `rate_base_text`, `stated_base.amount_text`, the rule text, `valid_from` and every cited link.

Builds: Phase 06 Stage 1 adds the row shape, its validation, its display in the review script and the pure helper with hand-checked golden values (Phase 06 plan step S1-A7); Stage 2 reads the row-1 store and shows the figure in the drawer. Words: every field name, enum value, reason and both labels pass the section 13 lists; `rate_text`, `rate_base_text`, `stated_rule.rule_text` and `stated_base.amount_text` join the closed source-text list (section 13).

## 13. No-verdict gate (PROPOSED; AC-19, C-7, C-20)

Files: `api/tests/pair_trading/test_no_verdict_contract.py` with lists in `api/tests/pair_trading/no_verdict.py` (Phase 01). The gate works on typed boundaries: response schemas, response payloads and rendered text. It does not scan source code for words. Each phase adds its own response models and seeded requests to the gate's explicit lists while it holds the file.

| Check | Target | Rule |
|---|---|---|
| Field names | every schema under `/api/pair-trading/` in `app.openapi()` | no name containing: sentiment, score, rank, signal, verdict, rating, confidence, bullish, bearish, recommend, suggest, pick, leader, laggard, outperform, importance, pressure, overhang, resilien |
| Allowed factual exception | `market_cap_rank` on the universe coin model | the one name allowed past the `rank` rule; it is the source's market-value position, not advice. The exception list lives in `no_verdict.py` with this reason; a test fails if the field appears on any other model or if a second exception is added without a reason. |
| Enum and Literal values | same schemas | same list plus: aggressive, passive, buying, selling, dumping, accumulation |
| Payload values | every string value not marked `source_text` in each seeded response (each phase for its endpoints; Phase 09 for all) | same lists |
| Rendered copy | text rendered by the section's components in vitest render tests and visible page text in the section's E2E specs, with source-text elements excluded by a `data-source-text` attribute | same lists |
| Third-party fields | adapter projections | fixture with a source-supplied score proves it is absent after projection and on disk |
| Planted-label check | the gate itself | goes red when a forbidden field name, enum value, payload value or rendered word is planted; stays green for the same word inside a `source_text` field |

Fields marked `json_schema_extra={"source_text": True}` are exempt from word checks and only from word checks. The marker may be put only on verbatim third-party text (headline title, summary, matched text, recipient label, method text, `kind_text` (the project document's own wording of how an unlock is released, section 12.1), `rate_text`, `rate_base_text`, `stated_rule.rule_text` and `stated_base.amount_text` (the project's own wording of a stated issuance rate, its base, its rule and its stated base amount, section 12.5), proposal title, proposal choice label); the gate holds the closed list of marked fields, so a computed field cannot hide behind the marker. A computed verdict is never exempt, whatever it is called. The three existing guard tests keep passing unchanged.

Vendor fields never kept (section 6 gate rule 5; owner 19-11-26, section 16): CoinGecko `trust_score` (tickers), `sentiment_votes_up_percentage` / `sentiment_votes_down_percentage`, `coingecko_score`, `developer_score`, `community_score`, `liquidity_score`, `public_interest_score`, `watchlist_portfolio_users`, any "insights" field and any fear-and-greed index. Each CoinGecko adapter's allow-list omits them and a fixture carrying them proves they are absent after projection and on disk.

Co-movement word list (CR-CM-1, section 17): in addition to the lists above, the field names, enum values, payload values and rendered copy of the co-movement models (`CoMoveResponse`, `CoMoveRow`, `CoMoveGridResponse`, the `/pair/context` additions) and of the co-movement components must not contain: decoupl, decorrelat, alpha, opportunit, strong, weak, "will move", "likely" (the caption "Past data only; not a forecast." is the one allowed use of "forecast"). The planted-label check covers this list too ("rank" and "confidence" planted in a co-movement label must fail). Allowed wording: "correlation of returns", "95% range", "residual volatility", "ratio volatility vs BTC", "BTC exposure at this split".

Coordination note (not an agreement): the perp lane plans its own site-wide label guard. Checked-in headline fixtures that contain its reserved words could trip it, depending on its scan scope. Phase 05 checks that scope at RESEARCH and reports; it does not edit the perp guard.

## 14. Seeder, env names and tests (PROPOSED)

- Env: `SCREENER_CACHE_ROOT` (EXISTING) redirects everything under `cache/pair_trading/`. New path overrides, resolved at call time, refused by the seeder when they point at the real files: `PAIR_TRADING_IDENTITY_PATH`, `PAIR_TRADING_SOURCES_PATH`. Phase 02 flag `PAIR_TRADING_COLLECTOR` (off under pytest and in the E2E env). Secret `PAIR_TRADING_COINGECKO_DEMO_KEY` (owner 2026-11-17; set 19-11-26 as a Windows user environment variable on the owner's PC): the owner's free CoinGecko Demo key, read at call time by every section 16 caller (Phase 02 identity probe; the Phase 04, 06 and 08 CoinGecko jobs) and sent only in the `x-cg-demo-api-key` header. It is never in the repo, `deploy/` files, `playwright.config.ts`, logs, URLs, error text or archives, and no test or seeder needs it (tests inject a fake key). Later phases declare their own override names in their plans with the same prefix.
- `api/scripts/seed_e2e_pair_trading.py` calls each phase's seed module explicitly. Seed modules write through the real store writers and run the real analytics, then `check()` asserts every designed state is present and exits non-zero with the missing states (pattern `seed_pairs` / `check_pairs_results`).
- Facts file: `web/e2e/.pair-trading-manifest.json`.
- E2E specs: `web/e2e/pair-trading-screen.spec.ts` (Phase 01 creates it for the coin list and status panel; 03 and 08 extend it while they hold the Screen page), `pair-trading-pair.spec.ts` (04; 08 and 07 extend), `pair-trading-timeline.spec.ts` (07), `pair-trading-headlines.spec.ts` (05, side lane), `pair-trading-supply.spec.ts` (06, drawer block), `pair-trading-section.spec.ts` (09). `web/e2e/pairs.spec.ts` must pass unchanged in every phase.
- Test kinds every phase plans (from `process/context/tests/all-tests.md`): hand-computed golden values for every figure; one write-then-read test per new store; a module-level autouse `isolated_cache` fixture; an opt-in `-m integration` real-shape pin per new adapter; fake-clock tests for any worker; mutation check of each distinct render branch; no test reaches the network.
- Risk tiers (`process/context/operating-instructions.md`): Phase 01 is RT3 plus Playwright (new route, `api/main.py`, public API); a phase adding a runtime or deploy script is RT4.

## 15. Change control

A contract change is a message to the contract owner with the section number, the reason and the phases affected. The owner edits this file and the registry, and notes the change at the top of the umbrella's Current Execution State. Phase plans never fork a contract locally.

Resolved change requests (contract owner, 17-11-26; phase plans 02, 04, 05, 06, 09 and the registry reconciled the same day):

- CR-05-1 (section 9, section 3): venue-host shares live in `budget_shares.json`, a shared entry file held 02 -> 04 (conditional) -> 05 -> 06 Stage 2 in execution order; a later phase adds only the row of a host it newly calls, with its own caller inventory and the owner's approval.
- CR-06-1 (sections 6, 12.1): supply-input candidates A and B added as `pending` candidates; adapter path `supply_inputs_<source>.py` (Phase 06 Stage 1, only for an approved source other than A); identity, units, time and permission rules fixed. No source is validated or approved by this change.
- CR-06-2 (section 12.3): reviewed project-statement file `unlock_annotations.json` and its reader, owned by Phase 06 Stage 2; primary-source and exact-match rules fixed.

Changes from the owner decisions of 2026-11-17 (contract owner, 17-11-26; Phase 02 plan, umbrella and registry reconciled the same day):

- CR-PT-02-3 (section 5 rules 9-10, section 6): perp identity rule (method `venue-field`, index constituents, venue multiplier) and the new evidence method `price-consistency` for Hyperliquid as a second venue. `Evidence.method` in `api/models/pair_trading/universe.py` and `web/lib/types/pair-trading/universe.ts` gains the value (Phase 02 by transfer).
- CR-PT-02-4 (section 5 rules 11-12, section 3): Hyperliquid quote correction and identity probe v2. The probe, its test and fixtures, and the `coins` block of `identity.json` transfer 01 -> 02.
- Owner decisions recorded:
  - D-PT-2: B, separate process. Sections 3 and 9.
  - D-PT-4: A. Section 8.2.
  - P-PT-INV answer and the three approved shares. Section 9.
  - P-PT-FX: Bitstamp after the fill probe, Kraken fallback. Sections 6 and 8.6.
  - Source approvals. Section 6.
  - Phase 06 supply input: CoinGecko `/coins/markets`, Demo key, `retain_raw` no, 12:00 local with catch-up; DefiLlama rejected. Sections 6, 12.1 and 14.
- Corrections: section 1 (perp S1 code is in this checkout), section 2 (cache path is relative to `CACHE_ROOT`).

Changes from the owner decisions of 2026-11-18 and the Phase 02 validation (contract owner, 18-11-26; registry, umbrella and phase plans 02, 06 and 09 reconciled the same day):

- CR-06-2 withdrawn (18-11-26): no `unlock_annotations.json`; the `treasury_transfer` and `relocked` flags live in the curated schedule files (section 12.3).
- Sections 6 and 12 changed: unlock source = owner-curated schedule files (`curated-unlock-schedules`), the cited-page watcher (`unlock-page-watch`) and the XRPL escrow evidence check (`xrpl-escrow`); `defillama-emissions` kept as a rejection record only. Section 13 adds `kind_text` to the `source_text` list.
- R-1 (registry): the four Phase 01 data-pinning assertions became a shared entry with sequential holders (02 first; 06 Stage 1 and later approving phases on the sources-gate assertion; each route-adding phase on the paths assertion).
- R-2 (registry): Phase 02 rows name `test_seed_collection.py` and `CollectionStatus.test.tsx`.
- R-3 (sections 6, 9): `bitstamp-spot` and `kraken-spot` have family `conversion`; back-off lengths 429 60 s, 403 600 s, 418 3,600 s doubling to 3 days.

Changes from the owner decision of 2026-11-19 (CoinGecko free plan; contract owner, 19-11-26; registry, umbrella and phase plans 03, 04, 06 and 08 reconciled the same day; the Phase 02 plan was not edited because its EXECUTE was running):

- CR-CG-1 (new section 16): nine CoinGecko Demo-plan rows with cadence, allow-lists, identity rules, attribution, refresh rule, failure states and owning phase.
- Section 6: approval records for `coingecko-supply` (widened to row 1, display added) and the seven new row ids.
- Section 9: caller C14 and the `api.coingecko.com` caps (9,500 per UTC month, 50 per 60 s; Phase 02 builds the multi-window ledger and the row).
- Section 12.1: the daily archive reads the hourly row-1 snapshot (no extra call) and goes through the budget; key failure reason renamed "Demo key missing".
- Section 13: CoinGecko vendor fields never kept. Section 14: the key's header and callers.

Change from the owner decision of 2026-11-20 (co-movement with BTC; contract owner, 20-11-26; registry, umbrella and phase plans 03 and 04 reconciled the same day; the Phase 02 plan was not edited because its EXECUTE was running):

- CR-CM-1 (new section 17): co-movement measures, windows, the 80% coverage rule, display rules and wording. Section 7: parameters `chart` and `cm` (Phase 03 adds their parsing to the frozen `selection.ts` by this change, own lines only). Section 10: `/screen/co-movement`, `/screen/co-movement/grid`, and the `/pair/context` extension. Section 13: the co-movement word list and the new models. Section 3 and the registry: `CoinTable.tsx` holders 01 -> 03 -> 08, `CoinDetail.tsx` holders 01 -> 03 -> 06 Stage 2. Phase 03 and Phase 04 Validate Contracts need a PVL that covers this change.

Changes from the owner decisions of 2026-11-20 on CoinGecko storage (Q-CG-1 and Q-CG-2 of the Phase 06 Stage 1 Validate Contract; contract owner, 20-11-26; registry, umbrella and the CoinGecko step text of phase plans 04, 06 and 08 reconciled the same day; the Phase 02 plan was not edited because its EXECUTE was running; Phase 06's Validate Contract section was not edited and its validator re-checks the changes listed there):

- CR-CG-2 (O-CG-STORE, option "pragmatic"; sections 16.1, 16.2, 16.3, 16.4, 16.5, 12.1): current values (price, supply, market value, profiles, tickers, derivatives, global and category figures, treasury holdings, the latest aggregate price) refresh at least daily and read `stale` (reason `CoinGecko value older than 24 h`) when older than 24 h; dated daily records (the supply archive member, the row-5 365-day history) are kept as history, stamped with their date and "via CoinGecko"; row 4 keeps only the newest profile per coin; row-1 hourly snapshots are deleted after 48 h. Cadences: row 4 weekly -> daily, row 2 twice daily -> daily, row 8 weekly -> daily, row 5 adds a daily latest aggregate price for `no-market-data-source` coins (monthly history backfill kept). Budget recomputed (16.2) with the corrected row 4 and row 9 estimates.
- CR-CG-3 (O-CG-ENC, option "dpapi"; sections 16.3, 16.4, 12.1): every stored CoinGecko response value (prices, supply, volumes, market values, profiles, tickers, derivatives, global and category figures, treasury) is encrypted at rest with Windows DPAPI (`CryptProtectData`, per-user scope) in `coingecko_store.py` (Phase 06 Stage 1 S1-CG1); readers decrypt; a file that fails to decrypt reads `source-unavailable`, reason `stored CoinGecko file unreadable`, value `None`, never 0. No new `ValueState` value.
- CR-CG-4 (section 16.3; Phase 02 Decision Summary O-10): the owner-run identity-probe script may run keyless with a 15 s pause; collector jobs (row 9's weekly job included) never call CoinGecko without the key. Closes Phase 06 condition C5's REF part; the probe's keyless script path is allowed, not a Phase 02 defect.
- R-4 (registry, Phase 06 Stage 1 condition C4): `api/tests/pair_trading/test_collector.py::test_the_committed_job_list_is_explicit_and_ordered` is a shared-entry assertion with the `collector_jobs.py` holder chain 02 -> 06 Stage 1 -> 04 -> 08 -> 06 Stage 2, each holder adding only its own lines (R-1 pattern); registry default order corrected to 01 -> 02 -> 06 Stage 1 -> 03 -> ...; Phase 02 hand-off: the collector is restarted after any pull that adds job lines.

Change from the owner decision of 2026-11-21 (Phase 02 identity-probe shares; contract owner, 21-11-26; umbrella reconciled the same day; the Phase 02 plan and `budget_shares.json` are Phase 02's and were not edited here):

- CR-PT-02-5 (O-19; section 9 caller C8 and the shares table): `fapi.binance.com` 240 of 2,400 weight per 60 s and `api.hyperliquid.xyz` 120 of 1,200 weight per 60 s, approved for the Phase 02 weekly identity probe's verification calls only, with no `collect`, `retain` or `display` change; the probe's `api.binance.com` and `api.bybit.com` calls also go through the ledger on those hosts' existing shares.

Change from Main's ruling of 2026-11-21 on a Phase 02 review finding (contract owner, 21-11-26; the Phase 02 plan and source were not edited here):

- CR-PT-02-6 (section 5 rule 8, section 8.3, section 8.4 `mode=btc`, section 17.2): `btc-reference` bars are not collected separately. A `btc-reference` market with the same (`source_id`, `market`) as a universe coin's `verified` market is read from that coin's series folder (`bitcoin`), with no second copy and no extra venue requests; a `btc-reference` market without a matching coin series reads `not-collected-yet`. `usdt-usd` and `usdc-usd` keep their own conversion series.

Changes from the Phase 03 PLAN-SUPPLEMENT of 2026-11-21 (contract owner, 22-11-26; Q-P03-1 = A and Q-P03-2 = A by Main as contract coordinator, Q-P03-3 = A and Q-P03-4 = A answered by the owner's approval of the Screen mockup as drawn, 2026-11-21; edits R-P03-1 to R-P03-7 of the Phase 03 plan applied to this REF, the registry and the umbrella; the Phase 03 plan and source were not edited):

- CR-P03-5 (21-11-26, Main as contract coordinator): section 8.3 adds `read_usd_bars_many` (Phase 03, by registry transfer of `bar_store.py`; existing Phase 02 functions unchanged).
- R-P03-1 (section 10 `/screen` row, section 17.4 `CoMoveRow`): `lines[]` gains `reason`, `market`, `first_bar`, `unavailable_since`, `observed_at`; the response gains `unavailable_by_state`, `universe_as_of`; `CoMoveRow` gains `market` and `is_btc_reference`.
- R-P03-3 (section 17.3 "Not shown, anywhere"): clipped lines on the returns chart are all listed at the axis edge (owner 2026-11-21); not an auto-labelled selection.
- R-P03-7 (section 17.3 "Coin list columns"): list columns follow the owner-approved mockup; the 90-day sparkline and change vs 90d move to the coin drawer.
- Phase 03 PVL condition C1 (21/22-11-26, contract owner on Main's request; closes C1): section 3 and the registry: Phase 03's `CoinTable.tsx` transfer covers the co-movement columns and the "Since anchor" cell with its per-coin show/hide toggle (SPEC outcome 11; Phase 03 plan P03-30), each phase adding only its own lines. Section 10 `/screen`: `lines[]` gains `is_btc_reference`, same meaning as on `CoMoveRow`.

Change from the owner decisions of 2026-11-27 (issuance stated as a rate; contract owner, 27-11-26; the Phase 06 plan and source were not edited here because its Stage 1 EXECUTE is running: the step text S1-A7 is drafted for Main to fold into the plan; registry unchanged, every touched file is already a Phase 06 Stage 1 row):

- CR-P06-RATE (owner 27-11-26; sections 12.1, 12.2, 12.3, new 12.5, 13): curated row kind `rate-based-issuance` with its own key set (stated `rate_percent`, `rate_text`, `rate_base` `total-supply` | `staked-supply` | `as-stated`, `rate_base_text`, optional `stated_rule`, `valid_from` = the date found), no stored token count, format 1 kept (existing hashes unchanged); `continuous-emission` and `has-schedule` admit rate rows; calculated figure `issuance_per_year_calculated` = rate x the row-1 `total_supply` of the newest snapshot, `stale` past 24 h, named `unavailable-input` reasons for a rule-only row, a staked or unmapped base and a missing snapshot or supply, and the fixed label `calculated from <rate>% x <supply field> (via CoinGecko) on <date>`; revisions of rate rows are `resized` only; rate rows give no unlock event, measure or timeline row; three new source-text fields. Phases affected: 06 (Stage 1 builds the row and the helper, Stage 2 shows the figure), 07 (no rate row reaches the timeline).
  - Pre-build validation P06Validate2-2 (27-11-26), fixes applied the same day: R1 `prov.observed_at` = the age timestamp (12.5); R2 both timestamps null = `unavailable-input`, overriding `coingecko_store.age_state` (12.5); R3 precision 100 with the `Inexact` trap and a named state past 100 digits (12.5); R4 no shape change under one `event_id` (12.2).
  - Owner addition (owner 27-11-26, for ETH: "Also store the staked total the same page states (44,188,630, quoted and dated), so a figure (≈1.10M ETH/yr) can be calculated and shown with its date"; sections 12.2, 12.5, 13): optional `stated_base` {`amount`, `amount_text`, `source_url`, `checked_at`} on a rate row, allowed only with `staked-supply` or `as-stated` (a validator problem with `total-supply`); with it the figure is rate x `stated_base.amount` / 100, `ok` with the statement's date (no 24 h rule), `prov` `curated-unlock-schedules`, label `calculated from <rate>% x <base name> <amount> as stated on <host> (checked <date>)`; a changed amount is `resized`; `stated_base.amount_text` is source text.
  - Final check P06Validate2-2 (27-11-26), fixes applied the same day: (1) rate-row keys `rate_base_source_url` and `recipient_label_source_url` (null = the row's `source_url`, otherwise on `project_domains`), and the rule that the five source-text fields hold only the page's words, each quote's page named by a URL field (12.5); (2) `prov.source_label` "CoinGecko markets" on the total-supply path and the `curated-unlock-schedules` row's label on the stated-base path (12.5).

Changes from the owner answers at the Phase 06 Stage 1 confirmation of 2026-11-28 (contract owner, 28-11-26; the Phase 06 plan and source were not edited here because the watcher change is being built in parallel; registry unchanged, every touched file is already a Phase 06 Stage 1 row):

- CR-P06-QUOTE (owner 28-11-26; section 12.5 source-text paragraph): a figure the page states only as a displayed value with its label (a stat card) is quoted as the value and its label joined by one space in display order, nothing added; the owner checks it in `show`. The ETH entry is unchanged. Phase affected: 06 (curation batches and the review script).
- CR-P06-WATCH-TEXT (owner 28-11-26; section 12.1 watcher bullet): the watcher's body hash becomes a visible-text fingerprint (HTML parsed, `script`/`style`/`noscript`/`template` contents and comments dropped, text nodes kept, whitespace collapsed, SHA-256 of the UTF-8 text); other text types are whitespace-collapsed; non-text bodies are hashed as raw bytes; body and text are never written or logged; each record carries `hash_kind` (`"visible-text-v1"` or `"raw-bytes"`); a `hash_kind` change makes the next check a baseline (no review item) that counts as check 1 of the `content-varies-each-fetch` rule. Reason: pages that look different on every visit raised a "changed" item daily. Phase affected: 06 Stage 1 (watcher, its tests and review list).
  - Precision (28-11-26; reviewer confirmed the executor's reading, contract and code aligned): the baseline compares with the newest earlier record that carries a hash, skipping status-only records (`deferred`, `refused`, failed, HEAD-only `unchanged`); a pre-switch `content-varies-each-fetch` mark does not keep `ETag`-only checking after a `hash_kind` change, and the count restarts at the baseline; unchanged validators on `HEAD` still mean `unchanged` with no GET, and a baseline happens only on a GET whose `hash_kind` differs from the newest hashed record; without a charset in `Content-Type` the body is decoded strictly as UTF-8 after honouring a UTF-8/UTF-16 byte-order mark, and if that fails the raw bytes are hashed with `hash_kind` `"raw-bytes"` (section 12.1 watcher sub-bullets).
  - Status-class changes (Main's decision 28-11-26, implemented in `8fedce69`): judged only between completed checks with a real HTTP outcome; `refused`, `skipped-host-refused`, `deferred`, `failed`, `robots-disallowed`, `host-not-approved` and `source-not-approved` records raise no status-changed item and are skipped when choosing the earlier status, so a transient refusal raises nothing while 200 -> 404 or 404 -> 200 still does; refusals keep their own handling (section 12.1 watcher sub-bullets).
  - Decoding (28-11-26; replaces the charset rule of the Precision sub-bullet above): the `Content-Type` charset when it names a known one (undecodable bytes replaced); otherwise a UTF-8 or UTF-16 byte-order mark, else strict UTF-8, else latin-1; a text body therefore always stays `"visible-text-v1"` and a change in its non-ASCII bytes still changes the hash; `"raw-bytes"` only for non-text types (section 12.1).
  - Run reason (28-11-26): `ok=True` with a reason joining `"<n> cited pages changed: review needed"` and the non-zero `"<n> refused, <n> failed, <n> robots-disallowed"` counts with `"; "`, empty on a clean run; any refused, failed or robots-disallowed URL flags the run (exit 2) and the reason is logged; status file and log only, not `SourceStatus` or the web panels (section 12.1; backlog B-l). T-P06-1 (registry, 28-11-26, Main as contract coordinator): `sources.record_status(ok=True, reason=...)` keeps the caller's reason instead of writing `""` (one line of the Phase 01 file `sources.py`, plus its sources-gate test lines, transferred to Phase 06 Stage 1).
- CR-P06-MANUAL-RECHECK (owner 28-11-26; implemented `f430a3d9`; section 12.1 watcher sub-bullets): the `unlock-page-watch` row of `sources.json` gains `manual_recheck` (list of {`url`, `reason`, `decided_on`, `record_ref`}, validated when read); a listed URL gets no request and a `manual-recheck` record (no status, hash or fetch time) that raises no review item, does not flag the run, is not counted in the status reason and is skipped when choosing the earlier status (added to the status-class rule's non-completed outcomes); the URL stays cited, so the next curation batch re-checks it by hand; after the listing is removed the next check is a baseline and records older than the newest `manual-recheck` record are not compared. First listing `https://whitebit.com/wbt` (live price, volume and 24 h change in its visible text). Phase affected: 06 Stage 1 (watcher, `sources.json` row, curation batches).
  - Redirect targets (28-11-26; review fix `31fbc4aa`): a listed URL is never requested as a redirect target either; a cited URL that redirects into a listed one gets a `manual-recheck` record (with its fetch time) and no request to the target (section 12.1).

Changes from the owner decisions and Main's rulings of 2026-11-29 on the Phase 04 PLAN-SUPPLEMENT (contract owner, 29-11-26; Q-P04-1 = A and Q-P04-2 = A by the owner, Q-P04-2 being an owner-approved change to the Pair mockup's exchange-table layout; Q-P04-3 = A and Q-P04-4 = C by Main as contract coordinator; edits R-P04-1 to R-P04-12 of the Phase 04 plan applied to this REF, the registry and the umbrella; the Phase 04 plan and source were not edited):

- R-P04-1 to R-P04-6 (29-11-26; owner decisions Q-P04-1 = A, Q-P04-2 = A and the Phase 04 PLAN-SUPPLEMENT findings): section 10 `/pair` (anchor fields, `inset`, `legs`, one `prov` per value with the limiting leg named) and `/pair/activity` (row kinds `venue-bars`, `coingecko-ticker`, `coingecko-derivative`; "via CoinGecko" rows directly under each exchange's own row; depth ±2%; nothing merged); section 17.4 `/pair/context` (per-leg 7d/90d correlation and `span` through `co_movement.leg_rows`, `corr_legs`, `beta_long`, `beta_short`); section 16.1/16.2 rows 2 and 3 (row 2 page 1 only with `dex_pair_format=symbol`; row 3 filtered by `coin_ids`, `exchange_ids`, perpetuals, `exchange_id` in the allow-list and the identity rule); section 6 (venue activity sources pending, not built by Phase 04; candidate row "bars, activity"); section 3 (`collector_jobs.py`: Phase 04 adds CoinGecko row 2 and 3 lines only; `budget_shares.json`: Phase 04 adds no row).
- CR-P04-3 (29-11-26, Main as contract coordinator, Q-P04-3 = A): section 8.3 adds read_usd_markets_many (Phase 04, by registry transfer of bar_store.py, add only; existing functions unchanged).
- CR-P04-4 (29-11-26, Main as contract coordinator, Q-P04-4 = C): co_movement.py adds leg_rows (Phase 04, by registry transfer, add only; existing functions unchanged).
- Phase 04 PVL wording follow-up (29-11-26, contract owner on Main's request): section 8.3 signatures name the `now=` keyword the code has (`read_bars`, `read_usd_bars`; `read_usd_bars_many` and `read_usd_markets_many` already did); section 16.4 row 2 (tickers) keeps only the newest copy per coin, written with `coingecko_store.replace_newest`, with no per-coin prune (rows 3, 6, 7 and 8 unchanged).
- CR-P06-REASON (08-12-26, owner grant, Phase 06 Stage 2a, backlog B-l): section 4 `SourceStatus` adds `reason: str | None = None` (`api/models/pair_trading/common.py`, `web` `common.ts`), filled only with a `PAIR_TRADING_CLOSED_CODES` code; the watcher's "review needed" maps to `archive_flagged`; counts stay in the status file and the log. Supersedes the "status file and log only" note in 12.1 for the code; the free-text reason stays off the API.
- CR-P06-KINDCODE (08-12-26, owner choice for PVL-1): `kind_text` is not a source-text field; Stage 2a exposes a closed computed kind code checked by the REF 13 word lists. The REF 13 source-text list is unchanged.
- CR-P06-2B (08-12-26, owner answers Q9-Q14 to the Stage 2b supplement; written by the Stage 2b PVL as contract owner): section 6 `bybit-margin` approved (collect, retain, display; `retain_raw` no; daily, keyless, existing `api.bybit.com` share), `okx-margin` rejected (OKX API Agreement 9.4); section 12.4 staking (B-1), exchange balances (B-2), labelled transfers (B-4) and buyback/burn (B-5) are "not built: no approved source" and are not Phase 06 exit conditions; Phase 06 closes on unlocks + Bybit borrow + row 8. Section 16.1/16.2 row 8 pinned from the docs page `docs.coingecko.com/demo/reference/companies-public-treasury` (read once 08-12-26): `GET /{entity}/public_treasury/{coin_id}` with `entity` in `companies`, `governments`, `per_page=250`, page 1 only; no transaction-history call; at most 10 calls a run.
- CR-P05-1..CR-P05-8 (09-12-26, owner answers Q1-Q10 to the Phase 05 supplement; written by the Phase 05a PVL as contract owner; full text in `phase-05-headlines_PLAN_16-11-26.md` "Phase 05a Owner Answers, Contract Changes and Reconciled Steps"): section 6 rows (Bybit announcements and instrument changes approved, 6 status sources approved, OKX and Bithumb announcements rejected, KuCoin/Bitget pending, 05b hosts approved but off); section 9 six status-host rows at 6 / 60 s, `api.bybit.com` unchanged, `budget.py` untouched; 05a collection through collector jobs (R-4 append); section 11.1 lane `service-status`, `source_state`, `pair_scope`, `chart_health`, 90-day metadata-only retention; section 13 source-text list adds `HeadlineItem.title`, `.summary`, `.source_state`, `HeadlineTag.matched_text`; registry Phase 05a rows; no new `DatasetSpec` (reuse `pair_trading_collector`).
- CR-P05-10..CR-P05-18 (09-12-26, owner answers Q-B1..Q-B12 to the Phase 05b supplement; written by the Phase 05b PVL as contract owner; full text in `phase-05-headlines_PLAN_16-11-26.md` sections 11, 13 and "Validate Contract (Phase 05b, 09-12-26)"): CR-P05-10 lanes `official`, `protocol` (section 11.1); CR-P05-11 section 6 05b rows approved, `snapshot-governance` 07 -> 05, Phase 07 reuses it (11.2); CR-P05-12 section 9 rows (SEC two rows sum 60 / 60 s), `budget.py` untouched, JSON rows written at 05b step 9; CR-P05-13 metadata only, source ratings dropped; CR-P05-14 runtime disabled marker carries `disabled_at`, expires after 24 h (one retry a day); CR-P05-15 XML: stdlib ElementTree, 2,000,000-byte cap, DOCTYPE/ENTITY rejected before parse, RSS/Atom allow-list, no new dependency; CR-P05-16 `pair_trading_collector` DatasetSpec reused, no `dataset_registry.py` edit; CR-P05-17 status reasons stay `PAIR_TRADING_CLOSED_CODES` (feed causes are marker/log constants, "feed disabled by publisher" is fixed UI copy per source id); CR-P05-18 `SEC_EDGAR_USER_AGENT` read from env for SEC and BLS, missing -> no request + `source_unavailable`, value never stored, logged or committed.
- CR-P07-1..CR-P07-5 (09-12-26, owner answers Q1-Q10 to the Phase 07 supplement; written by the Phase 07 PVL as contract owner; full text in `phase-07-timeline_PLAN_16-11-26.md` "Validate Contract (Phase 07, 09-12-26)"): CR-P07-1 section 10 `/timeline` and `/evidence` stay as pinned (research `pair_id`/`from`/`to`/`lanes` parameters and the `asset_leg`/`point|interval|gap` envelope dropped: legs = `TimelineRow.pinned`, gaps = `KindCoverage`); extension only: optional `kinds=` (subset of the `EventRecord` kinds, default all) so counts and coverage stay server-side, and `chart_health` on both responses (F-2); no conditions lane (not an `EventRecord` kind). CR-P07-2 the web window and lane filters are page-local Timeline URL params `tl_from`, `tl_to`, `tl_kinds`, mapped to `start`, `end`, `kinds`; `selection.ts` unchanged. CR-P07-3 section 11.2 rewritten: governance from Phase 05b stored Snapshot metadata + reviewed map, no Phase 07 collector. CR-P07-4 in-memory composition, no DatasetSpec or cache of its own; `/pair-trading/timeline` added to `serves_sections` of `pair_trading_collector` and `pair_trading_supply_archive`. CR-P07-5 custom SVG with the installed `d3-scale`/`layerchart` only, no new dependency (no axe package; keyboard and role checks).
- CR-P07-6 (10-12-26, owner UI decision; Phase 07 PVL as contract owner): the Timeline view adopts the research UI in full: four swim lanes (conditions context, headlines = `listing`/`delisting`/`market-wide`, governance = `governance-vote`, supply = `unlock`) on one axis with shared crosshair, per-coin sub-rows with the legs pinned; `TimelineResponse` gains `conditions_context` = the Phase 08 `ConditionsResponse` from `conditions.build_conditions("1d", now)` embedded unchanged (numbers only, no state name; no new `EventRecord` kind); URL params `tl_from`, `tl_to`, `tl_lanes` (supersedes `tl_kinds` of CR-P07-2); React SVG components with `d3-scale`, no Svelte island; the Pair evidence `dated_events` strip reuses the swim-lane component in compact mode.

## 16. CoinGecko free plan (19-11-26)

Owner decision 2026-11-19. Free Demo plan: 10,000 calls per calendar month, 100 per minute, allowance renews on the 1st. Key: `PAIR_TRADING_COINGECKO_DEMO_KEY` (section 14), header `x-cg-demo-api-key` only, base `https://api.coingecko.com/api/v3`. Endpoints are the Demo reference set listed at https://docs.coingecko.com/llms.txt (`demo/reference/*`, read 19-11-26); each owning phase re-reads its endpoint page at RESEARCH and pins the real shape on the owner's PC before its adapter is accepted.

Terms (https://www.coingecko.com/en/api_terms, as summarised by the owner 19-11-26; each owning phase re-reads them at RESEARCH): 4.2(i) no circumvention of limits (one key, no key rotation, no keyless fallback when the key is refused or the budget is spent); 4.3 "Powered by CoinGecko" attribution with a link on every page that shows CoinGecko data; 6.1 (read 20-11-26): "We do not encourage caching or storage of Data. However, if you must cache or store Data: 1. You should refresh the cache at least every 24 hours; 2. Strong encryption and other security measures should be applied to stored Data". Owner decisions 2026-11-20 on 6.1: O-CG-STORE (section 16.4 refresh and retention) and O-CG-ENC (DPAPI encryption at rest; the owner's PC is Windows 10 Home, no BitLocker or EFS, drive C: unencrypted, checked by Main 2026-11-20).

Excluded (not requested, or dropped at projection): `trust_score`, insights and fear-and-greed (vendor verdicts, D-2; section 13 list); paid-only endpoints (news, circulating-supply charts, token holders). Trending searches are not a row of this program (backlog `coingecko-trending-narrative_NOTE_19-11-26.md`).

### 16.1 Rows

| Row | Source id | Endpoint (Demo) | Cadence | Calls / month | Allow-listed fields | Identity rule | Owning phase |
|---|---|---|---|---|---|---|---|
| 1 | `coingecko-supply` (label "CoinGecko markets") | `GET /coins/markets?vs_currency=usd&ids=<universe ids>` | hourly | ~744 | `id`, `current_price`, `market_cap`, `circulating_supply`, `total_supply`, `max_supply`, `total_volume` (24 h aggregate), `price_change_percentage_24h`, `last_updated` | CoinGecko id of the universe snapshot (plus `alt_ids`) | 06 Stage 1 |
| 2 | `coingecko-tickers` | `GET /coins/{id}/tickers?depth=true&dex_pair_format=symbol`, page 1 only (default order `volume_desc`: the 100 highest-volume tickers by `converted_volume`; docs read 28-11-26) | daily (O-CG-STORE 20-11-26; was twice daily) | ~2,459 before paging | per ticker: `market.identifier`, `market.name`, `base`, `target`, `coin_id`, `target_coin_id`, `bid_ask_spread_percentage`, `cost_to_move_up_usd`, `cost_to_move_down_usd`, `volume`, `converted_volume.usd`, `last_traded_at`, `timestamp`, `is_stale`, `is_anomaly` (cost_to_move_up_usd / cost_to_move_down_usd = cost to move the price 2%, labelled "Depth ±2%"; shown in a separate "<venue> via CoinGecko" row directly under the venue's own row, owner 2026-11-29) | the request's CoinGecko id (registry key); rows are CoinGecko's per-venue view, labelled with the venue name and "via CoinGecko", never joined to a verified bar market | 04 |
| 3 | `coingecko-derivatives` | `GET /derivatives?coin_ids=<CoinGecko ids of coins with a verified perp row (at most 250)>&exchange_ids=<CoinGecko derivatives exchange ids mapped to binance-usdm, bybit-linear, hyperliquid-perp>&contract_type=perpetual&per_page=250`, a next page only while a page holds 250 rows | every 4 h | ~186 | `market`, `exchange_id`, `symbol`, `index_id`, `contract_type`, `price`, `index`, `basis`, `funding_rate`, `open_interest`, `volume_24h`, `last_traded_at` (`open_interest` and `volume_24h` in USD (docs); `funding_rate` and `basis` units pinned at Phase 04 CG6) | a row attaches to a coin only when (`exchange_id` mapped to `source_id`, `symbol`) equals a `verified` perp row of that coin in `identity.json` (section 5 rules 9 and 10; the map and the symbol forms pinned by Phase 04 CG6); CoinGecko's `coin_id` never attaches a row; otherwise `identity-unverified`, no figure | 04 |
| 4 | `coingecko-coin-profile` | `GET /coins/{id}?localization=false&tickers=false&market_data=false&community_data=false&developer_data=false&sparkline=false` | daily (O-CG-STORE 20-11-26; was weekly) | ~2,459 | `id`, `symbol`, `platforms` / `detail_platforms` (contract address per platform), `links.homepage`, `links.blockchain_site`, `links.whitepaper`, `links.repos_url`, `categories`, `last_updated` | CoinGecko id | 06 Stage 1 |
| 5 | `coingecko-market-chart` | `GET /coins/{id}/market_chart?vs_currency=usd&days=365&interval=daily` (history); latest daily aggregate price for `no-market-data-source` coins by the same endpoint with a short `days` window (exact `days` value pinned by Phase 08 at RESEARCH) | 365-day backfill once, then monthly history; latest price daily (O-CG-STORE 20-11-26) | ~529 | `prices`, `market_caps`, `total_volumes` (time, value) | CoinGecko id | 08 |
| 6 | `coingecko-global` | `GET /global` | hourly | ~744 | `total_market_cap.usd`, `total_volume.usd`, `market_cap_percentage`, `market_cap_change_percentage_24h_usd`, `active_cryptocurrencies`, `markets`, `updated_at` | none (market-wide) | 08 |
| 7 | `coingecko-categories` | `GET /coins/categories` | daily | ~32 | `id`, `name`, `market_cap`, `market_cap_change_24h`, `volume_24h`, `updated_at` | category id; a coin's categories come from row 4 | 08 |
| 8 | `coingecko-treasury` | `GET /{entity}/public_treasury/{coin_id}?per_page=250` (`entity` = `companies` then `governments`; page 1 only = the 250 largest holders by `total_holdings_usd_desc`, the default order; docs `demo/reference/companies-public-treasury` read 08-12-26, CR-P06-2B). Coins: universe coins in the pinned candidate list (docs examples `bitcoin`, `ethereum`, `solana`, `binancecoin`; final list from the owner-PC probe), at most 5 coins, so at most 10 calls a run. No transaction-history call | daily (O-CG-STORE 20-11-26; was weekly) | ≤ 324 | top level `total_holdings`; per entry of `companies[]` / `governments[]`: `name`, `symbol` (nullable), `country`, `total_holdings`, `total_entry_value_usd`, `percentage_of_total_supply`. Dropped: `total_value_usd`, `market_cap_dominance`, `total_current_value_usd` | CoinGecko id | 06 Stage 2 |
| 9 | identity probe (Phase 01/02 probe rows) | `GET /coins/{id}/tickers?exchange_ids=` per exchange, paged (section 5 rule 12) | weekly (collector job, key only); owner-run script by hand | ≥ ~673 | as Phase 02's probe | section 5 | 02 (already) |

Any field not listed is dropped at the adapter boundary (section 6 rule 5). Row 4's links are curation inputs (Phase 06 Stage 1 batches) and identity evidence candidates; they never make a market `verified` on their own.

### 16.2 Budget (recomputed 20-11-26 for O-CG-STORE)

Counting basis: 76 coins (the reviewed `identity.json`, 20-11-26), 14 of them with no `verified` market (row 5's daily price set), a 31-day month. A "daily" row is checked by an hourly collector job that requests only the coins whose newest stored copy is older than 23 h, so each coin is refreshed about every 23 to 24 h and never passes the 24 h stale line by schedule: 744 / 23 ≈ 32.35 refreshes per coin per month.

| Row | Cadence | Calls / month | Working |
|---|---|---|---|
| 1 | hourly | 744 | 1 call (≤ 250 ids) x 24 x 31 |
| 2 | daily | 2,459 | 76 x 32.35, page 1 only (O-CG-STORE); a second page or a per-exchange request (`exchange_ids` takes one exchange) is a new owner decision under the headroom rule |
| 3 | every 4 h | 372 | 6 x 31 x 2 pages: measured at Phase 04 F4 (04-12-26 to 05-12-26: every run needed 2 pages, 271 rows; 210 of 218 verified perp rows matched); capped at 5 pages per run (Main 04-12-26), worst case 930 |
| 4 | daily | 2,459 | 76 x 32.35 (P06Validate2: ~328 at weekly) |
| 5 | monthly history + daily latest | 529 | 76 monthly + 14 x 32.35 = 453 (the one-time 365-day backfill, 76 calls, falls in its own month and fits that month's headroom) |
| 6 | hourly | 744 | 24 x 31 |
| 7 | daily | 32 | 1 x 32.35 |
| 8 | daily | 324 | ≤ 10 calls a run (≤ 5 coins x 2 entity types, page 1 only; CR-P06-2B) x 32.35 |
| 9 | weekly | ≥ 673 | 76 x 2 exchanges x ≥ 1 page x 31 / 7 (P06Validate2: ≥ 655 at 74 coins) |
| Total | | 8,336 | row 3 measured (F4); was 8,150 |
| Owner cap (ledger) | | 9,500 per UTC month; 50 per 60 s | |
| Left under the cap | | ~1,164 (12% of the cap); worst case with row 3 at the 5-page cap: 8,894 total, ~606 left | paging of rows 2 and 9, calls after a 429 back-off, owner-PC shape probes, the row-5 backfill month |
| Plan allowance | | 10,000; 500 kept outside the cap | |

Fit: 8,150 is under 9,500 with ~1,350 left, before row-2 paging. Row 2 is the one row that may not fit: `/coins/{id}/tickers` without `exchange_ids` lists every venue, so large coins need more than one page, and the pages per coin are not measured yet. About 41 extra coin-pages per daily cycle fit in the headroom (1,350 / 32.35); more than that does not fit at a daily cadence. Phase 04 records pages per coin at RESEARCH on the owner's PC; if the measured total passes 9,500, Phase 04 stops and the owner chooses (for example a page limit per coin, an `exchange_ids` filter, or fewer coins), since a cadence slower than daily is no longer allowed (O-CG-STORE). No row is trimmed silently.

Per minute (50 per 60 s): jobs run one at a time in the collector's loop. Planned calls per hourly tick: row 1 one, row 6 one, row 3 one every 4 h, rows 2 and 4 at most 4 coins each (76 / 23 rounded up), row 7 one, row 5 at most 1 (14 / 23 rounded up), row 8 ~10 once a day; worst coinciding minute ≈ 1 + 1 + 1 + 4 + 4 + 1 + 1 + 10 = 23 before row-2 paging. Row 9's weekly job is paced 1.5 s (at most 40 per 60 s) and runs alone in the loop. The ledger refuses anything past 50 per 60 s, so a peak never exceeds the cap; it only moves the rest to the next tick. The ledger (Phase 02: `budget.py` with a monthly and a 60 s window for `api.coingecko.com` in `budget_shares.json`) is the only gate; no caller keeps its own count.

### 16.3 Failure states (`Sourced.state` / `SourceStatus.state`, section 4; no new `ValueState` value)

| Condition | State | `reason` (exact text) | Behaviour |
|---|---|---|---|
| Ledger refuses: 9,500 reached this UTC month | `source-unavailable` (last good value dated) | `monthly-budget-reached` | no request until 00:00 UTC on the 1st |
| Variable unset or empty (any collector job, rows 1-9) | `source-unavailable` | `Demo key missing` | no request, no keyless fallback |
| 401 or 403 naming the key | `source-unavailable` | `Demo key rejected` | that job stops for the run; no retry with another key or none |
| 429 | section 9 back-off | `rate-limited` | host halted for every ledger caller |
| Current value older than 24 h (O-CG-STORE; `observed_at`, or `fetched_at` for a row without a source time, against the read time) | `stale` (value shown with its date); `SourceStatus.state` `stale` | `CoinGecko value older than 24 h` | exactly 24 h 00 min 00 s is still `ok`; 24 h + 1 s is `stale`. Dated history records (row 5 history, the daily supply archive member) are never `stale` for age: they are shown as dated history |
| Stored file fails to decrypt (DPAPI error, other Windows user, damaged bytes; O-CG-ENC) | `source-unavailable`, value `None` | `stored CoinGecko file unreadable` | never 0, never `missing`; the file is left in place for the owner; the next fetch writes a new file |

Keyless rule (CR-CG-4, matching Phase 02 decision O-10): collector jobs never call CoinGecko without the key. The one exception is the manual identity-probe script (`api/scripts/pair_trading_identity_probe.py`, run by the owner by hand): with the variable unset it may run keyless at a 15 s pause between requests (Phase 02 O-10); with the key it sends only the header and pauses 1.5 s. A refused or rejected key is never retried keyless, in the script or anywhere else.

### 16.4 Storage, refresh and display

- Store per row: `cache/pair_trading/coingecko/<source_id>/` through `api/data/pair_trading/coingecko_store.py` (append per fetch, atomic, UTC; `observed_at` = the source's update time, `fetched_at` kept apart). `retain_raw` no.
- Encryption at rest (O-CG-ENC, owner 2026-11-20; terms 6.1.2): every stored CoinGecko response value (prices, supply, volumes, market values, profiles, tickers, derivatives, global and category figures, treasury holdings and transactions) is written only by `coingecko_store.py`, which encrypts each file with Windows DPAPI `CryptProtectData` in per-user scope (no `CRYPTPROTECT_LOCAL_MACHINE`; called through `ctypes` on `crypt32.dll`, no new dependency) and decrypts with `CryptUnprotectData` on read. Every later CoinGecko row (2-8, and the supply archive member of section 12.1) uses this store; no module writes CoinGecko values in clear text. Readers (the API process and the one-shots) must run as the same Windows user as the collector. Tests inject a fake codec through the store's context; a Windows-only test round-trips real DPAPI and proves the bytes on disk differ from the plain JSON. Out of scope: ledger counts, run files without values, `sources.json`, fixtures (test data) and the identity probe's proposal and report (registry-shaped identity decisions; no CoinGecko price, supply or volume values).
- Refresh and retention (O-CG-STORE, owner 2026-11-20, option "pragmatic"; terms 6.1.1):
  - Current values (rows 1, 2, 3, 4, 6, 7, 8 and row 5's latest daily aggregate price) refresh at least daily and read `stale` past 24 h (section 16.3).
  - Row 1 hourly snapshots: deleted 48 h after `fetched_at` (a snapshot exactly 48 h old is kept; 48 h + 1 s is deleted) by `coingecko_store.prune`, run by the row-1 job after each fetch; the newest snapshot is never deleted by age alone.
  - Row 4 profiles and row 2 tickers: only the newest copy per coin is kept; a successful fetch replaces the previous copy atomically (`coingecko_store.replace_newest`; no per-coin prune for these rows).
  - Rows 3, 6, 7, 8: newest copy per key kept, older copies deleted after 48 h, as row 1 (the owner named no history for these rows; dated history for them needs a new owner decision).
  - Dated history kept as history: the daily supply archive member (section 12.1) and row 5's 365-day daily history. Each record carries its UTC date and the label "via CoinGecko"; they are never shown as current values.
- Row 5 is a separate series kind, `coingecko-aggregate-daily`: labelled "CoinGecko aggregate", never read by `read_bars` / `read_usd_bars`, never a bar source for a ratio, return or condition number and never mixed with venue bars, unless the owner later approves otherwise. Its only display is a daily aggregate US-dollar price for coins that read `no-market-data-source` (section 5 rule 1), in the coin list on Screen by Phase 08 (Phase 08 holds `web/app/pair-trading/page.tsx` after Phase 03 and is the first holder of that surface once row 5 exists).
- Attribution: `web/components/pair-trading/CoinGeckoAttribution.tsx` ("Powered by CoinGecko", linked to coingecko.com), owned by Phase 03, mounted once in `web/app/pair-trading/layout.tsx` so every view and the drawer carry it.

### 16.5 Routing

| Row | Phase | `collector_jobs.py` line | New files (registry) |
|---|---|---|---|
| shared | 06 Stage 1 | - | `coingecko_client.py` (key header, `budget.acquire`, failure states, projection helper), `coingecko_store.py`, their tests |
| 1, 4 | 06 Stage 1 | hourly row 1, row 4 hourly check (coins older than 23 h, at most 4 per tick) | `supply_inputs_coingecko.py` (row 1, now hourly), `coingecko_coin_profile.py` |
| 2, 3 | 04 | row 2 hourly check (coins older than 23 h, at most 4 per tick), 4-hourly row 3 | `activity_coingecko_tickers.py`, `activity_coingecko_derivatives.py` (venue rows in `/pair/activity` labelled "via CoinGecko", never summed) |
| 5, 6, 7 | 08 | monthly row-5 history (plus a one-time backfill command) and the daily latest price for `no-market-data-source` coins, hourly row 6, daily row 7 | `coingecko_market_chart.py`, `coingecko_global.py`, `coingecko_categories.py`; `GET /conditions/market` (rows 6, 7) and `GET /conditions/aggregate-prices` (row 5, no-market coins only) |
| 8 | 06 Stage 2 | daily row 8 | `supply_treasury_coingecko.py` (drawer supply evidence) |
| 9 | 02 | Phase 02's own line | Phase 02's probe files |

`collector_jobs.py` holders in execution order: 02 -> 06 Stage 1 -> 04 -> 08 -> 06 Stage 2, each adding only its own job lines. The job-list pin `api/tests/pair_trading/test_collector.py::test_the_committed_job_list_is_explicit_and_ordered` follows the same chain as a shared-entry assertion (registry, R-4 20-11-26): each holder appends only its own expected factories, from its own constant, and never rewrites another phase's lines. The collector process reads `collector_jobs.py` at start, so the owner restarts the collector after any pull that adds job lines (Phase 02 hand-off; each later phase's live step names the restart). Each row's `sources.json` record is written by its owning phase: status `approved`, date 2026-11-19, scope collect, retain, display, `retain_raw` false, `key_required` true, `record_ref` "pair-trading-contracts_REF_16-11-26.md section 16 (owner decision 2026-11-19)".

## 17. Co-movement with BTC (owner decision 2026-11-20; CR-CM-1)

Owner decision 2026-11-20: build it, the Screen part in Phase 03 and the Pair-view part in Phase 04. Design Option A of the display study (`research-btc-correlation-display.md`, 19-11-26; mockup `corr_display_mockup.svg`), with the owner's defaults below replacing that study's 60-bar minimum. Evidence (`research-btc-correlation.md`, pre-registered, 2026-11-20): low correlation with BTC goes with larger later moves against BTC and larger pair spreads (also in the 2025-26 holdout), but adds nothing beyond residual volatility; most falls in correlation reflect BTC calming down or a change of beta; no direction result survives costs; the best predictor of a pair's spread swing is the pair's own trailing 30-day spread volatility. So the feature shows measured facts only. This is an addition beyond the frozen SPEC's wording (SPEC outcome 16 names pair co-movement only); it is recorded as an owner decision, the SPEC is not edited.

### 17.1 Measures (computed once in `api/analytics/pair_trading/co_movement.py`, Phase 03; C-10)

All inputs are US-dollar bars from `read_usd_bars` (section 8.6). Per bar, the log return `r_t = ln(close_usd_t / close_usd_{t-1})`; a return exists only when both bars and both conversion bars exist (no return spans a gap). Coin and `btc-reference` returns are paired on `ts_open` (pairwise deletion); nothing is filled, carried or interpolated. Standard deviations use `n - 1`.

| Measure | Field | Formula |
|---|---|---|
| Correlation of returns with BTC | `corr_btc` (`CorrValue`: `r`, `low`, `high`) | Pearson `r = S_cb / sqrt(S_cc * S_bb)` over the `n` paired returns (`S_xy` = sum of products of deviations from the mean) |
| 95% range | `low`, `high` | Fisher z: `tanh(atanh(r) -/+ 1.96 / sqrt(n - 3))`; shown as "95% range" |
| Beta to BTC | `beta_btc` | OLS slope `S_cb / S_bb` on the same returns |
| Residual volatility per day | `residual_vol_per_day` | `sqrt(SSR / (n - 1)) * sqrt(bars per day)`, `SSR` = sum of squared OLS residuals `r_c - a - beta * r_b` (`a` is internal, never returned or named in a field); equals `std(r_c) * sqrt(1 - r^2) * sqrt(bars per day)` |
| Ratio volatility vs BTC per day | `ratio_vol_per_day` | `std(r_c - r_b) * sqrt(bars per day)` (std of `Δ ln(close_usd_c / close_usd_btc)`). Here, and only here, the same-quote shortcut of 8.4 is exact: when coin and BTC share a native quote the conversion cancels in the ratio and native prices may be used. Correlation, beta and residual volatility never use the shortcut |
| BTC's own volatility per day (context) | `btc_vol_per_day` | `std(r_b) * sqrt(bars per day)` over the same window; returned for the 7d and 90d windows and shown next to the 7d and 90d correlation |
| Change against the 90-day value | `corr_btc_change_vs_90d` | `corr_btc(window).r - corr_btc(90d).r`, same bar size; a signed number |
| Rolling 30-day line | `corr_btc_history` | rolling 30-day `r` at the chosen bar size, one point per day over the last 90 days; `null` where that point's window fails the coverage rule (a gap in the line, never 0) |
| With the chosen leg | `corr_with_leg` | same as `corr_btc` against the leg's series, only when `with=` is given |
| Pair spread volatility (Phase 04) | `pair_spread_vol_per_day` | `std(r_L - r_S) * sqrt(bars per day)` over the trailing 30 days at the chosen bar size (std of `Δ ln(close_usd_L / close_usd_S)`); same-quote legs may use native prices (exact cancellation, as 8.5) |
| BTC exposure at the split (Phase 04) | `btc_exposure_at_split` | `wl * beta_L - (1 - wl) * beta_S`, at the user's `wl`; the arithmetic is printed beside it. No "neutral" split is computed or shown |

Phase 04 reads the per-leg values through `co_movement.leg_rows(coin_ids, with_id, tf, window, now) -> list[CoMoveRow]`, which builds rows with the same code as `build_co_movement` for only the given coins (CR-P04-4).

`bars per day`: 24 (1h), 6 (4h), 1 (1d); the label states the factor ("scaled by √24").

### 17.2 Windows, bar sizes and the coverage rule

- Bar sizes `1h`, `4h`, `1d`; windows `7d`, `30d`, `90d`. Default `1h` over `30d` (720 returns). The 7d and 90d values are shown as context next to the default.
- Expected returns per cell: 1h 168 / 720 / 2,160; 4h 42 / 180 / 540; 1d 7 / 30 / 90. The cell 1d x 7d is **not shown** (owner: no daily-return correlation under 30 days); it reads "not shown: daily returns over 7 days" and the server refuses `tf=1d&window=7d` with 422.
- **Coverage rule (replaces the display study's 60-bar minimum):** a value is computed only when `bars_used >= ceil(0.8 * bars_expected)`; otherwise the state is `not-enough-history` with `bars_used`, `bars_expected` and the coin's first bar. Example 1h x 30d: 576 of 720 (80.0%) gives a value, 575 of 720 (79.86%) does not. A coin listed inside the window simply has fewer returns; nothing is borrowed from another venue.
- No `btc-reference` bars in the window: every row `unavailable-input` naming the BTC series. `btc-reference` bars are the matching universe coin's series (`bitcoin`), read from that coin's folder, never a separate copy (section 5 rule 8, CR-PT-02-6); if no coin series matches, the reference itself reads `not-collected-yet` and every row is `unavailable-input` naming it. A series with zero variance: `unavailable-input` for that coin. No conversion bar at all in the window for a quote: `conversion-unavailable`; some missing conversion bars only lower `bars_used`. Other states as section 4 (`identity-unverified`, `no-market-data-source`, `not-collected-yet`, `source-unavailable` and `stale` with the last good value dated).

### 17.3 Display rules (Option A)

- Screen: a second chart tab "Co-movement with BTC" beside "Returns since anchor" (URL `chart`, section 7). Scatter: x = correlation of returns with BTC (fixed domain -0.2..1.0, lower values drawn at the edge and listed), y = ratio volatility vs BTC per day on a log scale. Neutral dots; the chosen legs keep their leg colour; no threshold lines; labels only on the chosen legs and the hovered coin. Brushing a rectangle filters the coin list (view state, not URL). Coins not drawn are listed by name with their state.
- Coin list columns (owner mockup 2026-11-21): correlation of returns with BTC at the cm window with its 95% range as "0.88 (0.87–0.90)", 7d and 90d correlation, beta, residual volatility per day, ratio volatility vs BTC per day, bars used ("720/720"), series (source, market, quote -> conversion source); BTC's own 7d and 90d volatility shown once beside the 7d / 90d headers; the BTC row reads "reference (1.00)". The 90-day sparkline (rolling line) and the change vs 90d are in the coin drawer. "Co-movement with <LEG>" once a leg is chosen. Sorting is client-side on server numbers; rows without a value stay last in both directions, with their count in the caption.
- Coin drawer: a 3 x 3 grid (1h / 4h / 1d x 7d / 30d / 90d; each cell value, 95% range and bars used, or its state), the rolling 30-day correlation line over the last 90 days with gaps (the 90-day sparkline, moved from the coin list by R-P03-7), the change vs 90d, residual and ratio volatility, BTC's own 7d and 90d volatility, source, quote and conversion source.
- Pair view (Phase 04): each leg's beta and residual volatility, the pair's own trailing 30-day spread volatility, and BTC exposure at the chosen split.
- Not shown, anywhere: decorrelation badges or alerts, colour by value (cells have no fill; position carries the value), pair scores such as `|rho_A - rho_B|` or `min(rho_A, rho_B)`, direction arrows, daily-return correlation under 30 days, a computed neutral split, auto-labelled extremes (labels picked because a value is notable). On the returns chart (section 8.4 display, owner 2026-11-21) the axis is scaled to the bulk of coins and every line that leaves the axis is clipped at the edge and listed there with its peak and latest value; that list is complete, so it is a fact about the axis, not a selection.
- Wording: "correlation of returns", "95% range", "residual volatility", "ratio volatility vs BTC", "BTC exposure at this split", "Past data only; not a forecast." Never "rank", "confidence", "score", "decoupling", "alpha", "opportunity", "strong", "weak" (section 13 co-movement list).

### 17.4 Endpoints (section 10)

- `GET /api/pair-trading/screen/co-movement?tf=&window=&narr=&with=` (Phase 03, module `screen`): `CoMoveResponse` with `tf`, `window`, `coverage_rule` ("80% of expected returns"), `reference` (`Sourced[WindowSpan]` of `btc-reference`, plus `btc_vol_per_day` for 7d and 90d at `tf`), `with_leg`, `rows[]: CoMoveRow` (`coin_id`, `symbol`, `corr_btc`, `corr_btc_7d`, `corr_btc_90d`, `corr_btc_change_vs_90d`, `beta_btc`, `residual_vol_per_day`, `ratio_vol_per_day`, `corr_btc_history`, `corr_with_leg`, `span: WindowSpan` with `start`, `end`, `bars_expected`, `bars_used`, `first_bar`; `quote`, `source_id`, `market`, `fx_source_id`, `is_btc_reference` (true only for the row whose series is the `btc-reference` series; shown as "reference (1.00)" / "reference series", computed values kept)), `coverage`, `sources`, `generated_at`. Rows in universe order; no position or order field. 422 on a bad `tf`, `window`, the pair `1d`/`7d`, or an unknown narrative; 404 on an unknown `with`.
- `GET /api/pair-trading/screen/co-movement/grid?symbol=` (Phase 03): `CoMoveGridResponse`, one coin's 3 x 3 grid and rolling line for the drawer, same value types.
- `GET /api/pair-trading/pair/context?long=&short=&tf=&window=&wl=` (Phase 04, extended): adds per leg `corr_btc`, `corr_btc_7d`, `corr_btc_90d`, `beta_btc`, `residual_vol_per_day` and `span` (the Screen's own row values for the same `cm`, through `co_movement.leg_rows`, not recomputed), and for the pair `corr_legs` (correlation of the two legs' returns with 95% range and span), `pair_spread_vol_per_day` (trailing 30 days, its own `WindowSpan`) and `btc_exposure_at_split` with `wl`, `beta_long` and `beta_short` echoed; each `Sourced` with its `WindowSpan`.

Every `Sourced` carries `prov` with `source_id`, `venue`, `quote`, `fx_source_id`, `fx_observed_at` (newest conversion bar used), `observed_at` (close of the newest bar used) and `unit`.

### 17.5 Research candidate (not a feature)

Re-run the pre-registered direction test (`research-btc-correlation.md`, `PREREG.md`) on the site's own bars once six months of Phase 02 1h bars exist for the eligible list, cost- and funding-adjusted, out of sample. Until then no direction is shown or implied. Recorded in the umbrella and as backlog note `btc-comovement-direction-retest_NOTE_20-11-26.md`.
