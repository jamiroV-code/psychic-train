# narrative-mindshare

<!-- Part of my_site -->

## Scope

Tracks attention and narrative strength across sectors and assets, so that a price or statistical signal can be read against how crowded or ignored its story is. Covers attention time series, relative mindshare between sectors, and change-in-attention measures.

## Key Source Files

Real, shipped code as of 2026-09-24 (narrative-dashboard RFC-1..6, code-complete, EVL-confirmed,
committed to branch `claude/kind-tesla-tat3vo` @ `7ef8eb3`):

- `api/analytics/narrative/{scoring,trigger,mapping}.py` — the original RFC-003 backend (unchanged
  behavior); `history.py` and `exchange_attention.py` (new) — composite/comparison/change maths and
  the display-only exchange proxy
- `api/routers/narrative.py` — `get_categories` (unchanged) + new `get_history`
  (`GET /api/narrative/history`)
- `api/models/narrative.py` — `NarrativeCategory` (unchanged) + new additive history models
- `api/data/{pytrends,reddit,coingecko}_adapter.py` (unchanged) + `hyperliquid_narrative_adapter.py`
  (new, 9th adapter in the repo, keyless ccxt Hyperliquid perps)
- `api/data/narrative_category_map.json` — new, user-editable curated map (see Notes below);
  `api/analytics/narrative/mapping.py::LEGACY_COIN_CATEGORY_MAP` stays frozen and drives
  `/categories`/`/screener`
- `api/scripts/{snapshot_narrative.py,backfill_pytrends_history.py}` — nightly forward-archive (run on the owner PC by
  the freshness supervisor, dataset `narrative_proxies`) + one-off pytrends backfill
- `web/app/narrative/page.tsx`, `web/components/narrative/*` — the standalone dashboard
- `web/components/screener/NarrativeStrip.tsx` — unchanged, proven byte-compatible

## Related Context

- `process/context/all-context.md` -- root router, stack decisions and open decisions
- `process/context/data-sources/all-data-sources.md` -- the data-availability problem for this feature is documented there

## Notes

**How to edit the narrative map (added 2026-09-24, narrative-dashboard RFC-1):**
- Edit `api/data/narrative_category_map.json` → `"map"`. Keys are UPPERCASE tickers; values are a
  seed category id from `api/data/narrative_categories.json` (`ai`, `rwa`, `l2s`, `memecoins`).
- No code change or restart: the API re-reads the file when its modification time changes.
- Bad entries (lowercase symbol, unknown category) are skipped with a logged warning; the rest load.
- This map drives only `/api/narrative/history` and `/narrative` (coins not in the legacy map show as
  "narrative-only"). `/api/narrative/categories` and `/screener` stay on the frozen legacy
  BTC/ETH/HYPE map in `api/analytics/narrative/mapping.py` (option B) — do not edit that to widen coverage.

Scoped 2026-09-17 to **free proxies only, explicitly labelled**: Google Trends via the unofficial
`pytrends`, the Reddit API free tier, CoinGecko trending endpoints, and exchange volume /
new-listing activity as an attention proxy. No paid vendor until the signal demonstrably changes a
sizing decision on this project's own history.

That constraint shapes the build. Narrative values render with a visible data-quality caveat and
carry less weight than price-derived signals in any combined read. A failed fetch degrades this
feature to "unavailable" rather than taking a dashboard down — `pytrends` in particular is
unofficial and breaks periodically. Normalise within a source and compare change over time; levels
are not comparable across these providers.

## Current Status

Status: **code-complete, pending user verification** (24-09-26). All 6 RFCs of the
`/narrative` dashboard shipped, EVL-confirmed, committed and pushed
(`process/features/narrative-mindshare/active/narrative-dashboard_24-09-26/`). Outstanding before
archival: AC-3 (nightly cron actually firing) and AC-12 (real-cache walkthrough) both require the
user's own machine (this sandbox's egress proxy blocks all four providers); two manual-first
risk-pack review decisions are `PENDING`. See the plan's Resume and Execution Handoff for the exact
checklist. The plan stays in `active/` until those land.

## Folder Contents

```
process/features/narrative-mindshare/
  active/       -- in-progress plans for this feature (each task lives inside a {slug}_{date}/ task folder)
  completed/    -- archived completed plans
  backlog/      -- deferred/future plans
```

All artifacts (plans, specs, reports, references) colocate inside each `{slug}_{date}/` task folder. Do NOT create `reports/` or `references/` sibling dirs.

## Module map of the attention pipeline

Moved here on 24-12-26 from `process/context/all-context.md`, unchanged. The state words (for example "disabled") are those of 14 and 15-12-26; what is live now: `narrative_CLOSEOUT_20-12-26.md` and `process/context/current-state.md`.

**Onboarding and voices:** slice A modules `llm_onboarding_{record,clock,status}.py`, `venue_{classifier,status,client}.py`, pass record `state/last_daily_pass.json`, venue status `attention/_status/spot_volume_last_run.json`; slice B modules `venue_lists.py`, `enrichment_probe.py`, `universe_pit.py`, `llm_onboarding_gates.py`, approved files `coin_metadata.json` & `pair_identity.json` (4 MB cap), `enrichment.json`, PIT folder `attention/universe_pit/`, launcher steps `venue_lists`, `enrichment`, `pit`; P1b keyless voices `tg_parse.py`, `news_parse.py`, `voice_day.py`, `tg_fetch.py`, `news_fetch.py`, `voice_commit.py`, `voice_lists.py`, `telegram_channels.py`, `news_gov.py`, overlays `telegram_channels.json` & `news_sources.json`, batch cards `channel-list` & `feed-list`, one-time seeding script `api/scripts/propose_list_change.py`, night launcher `deploy/run-attention-voices.ps1` & task `deploy/register-attention-voices-tasks.ps1`

- /narrative has two tabs: My baskets (groups are baskets; attention chart and table) and Discovery (categories gaining attention).
- Attention store: `cache/attention/` under the PC data root (one row per completed UTC day per source); daily refresh by the PC task `mysite-attention-refresh` (`deploy/run-attention-refresh.ps1`; no GitHub workflow collects data since 2026-12-07); `api/scripts/record_probe.py` writes `<data root>/attention/probe_records.json` (seeded from the tracked `api/data/attention/probe_records.json`).
- **Zero-cost narrative pipeline P0 (14-12-26):**
  - Pure & catalog modules: `api/data/attention/source_catalog.py` (14 sources), `api/data/attention/scoring_settings.py` (`source_settings`, `SKETCH_K=16`, `union_breadth`, `smoothed_change`), `api/data/attention/coin_matcher.py` (`AliasTable`, `match`, `effective_attention`, `VoiceHasher`), `api/data/attention/spacing.py` (`counted_points`, `latest_segment`).
  - Impure & ledger modules: `api/data/attention/coin_aliases.py`, `api/data/attention/ledger_pacer.py` (`LedgerPacer`, `LedgerRefused`), `api/data/attention/close_archive.py` (`close_1d` store, 3 tiers `ohlcv`/`pair_bars`/`fetch` with `FETCH_ENABLED=True`, `coverage_report`, `calibration_allowed`), `api/data/attention/close_fetch.py` (spot-only venue reader + 2% overlap check).
  - Shadow snapshots & launcher: `signal_snapshots.shadow_dir(profile)` writes under `<cache>/attention/signals_shadow/<profile>/` (sibling of `signals/`), and `sources_newest` is recorded on new snapshots; `deploy/run-attention-refresh.ps1` runs `close_archive` after `pit`.
  - Carried to P1–P3: PL-16 (retire legacy GitHub `fetch_side` value), v4 `discovery.json` edit & hash-pin update, shadow profile names & launcher step (PL-9), DEX breadth rule (P1).
- **Zero-cost narrative pipeline P1a (15-12-26):**
  - Pure modules (`PURE_MODULES`): `api/data/attention/perp_symbols.py` (`SCALE`, `resolve`, `perp_names`, `not_applicable`), `api/data/attention/dex_pools.py` (`CHAIN_TABLE`, `qualifying_pools`, `aggregate`, `price_ok`).
  - Impure collectors & bootstrap: `api/data/attention/source_halt.py` (`<cache>/_state/halt/<source>.json`), `api/data/attention/perp_fetch.py` (`SourceStopped`, Binance USD-M + Hyperliquid `metaAndAssetCtxs`), `api/data/attention/perp_oi.py`, `api/data/attention/dex_fetch.py` (`token-pairs`/`tokens`), `api/data/attention/dex_activity.py`, `api/data/attention/dex_contracts.py` (CoinGecko platform bootstrap + `dex-contracts` batch onboarding card in `llm_onboarding_{store,telegram,run}.py`).
  - Stores (8, all `evidence_required=True`, `probe_exempt=True`): `perp_oi_binance`, `perp_oi_hyperliquid`, `dex_activity`, `funding_binance`, `funding_hyperliquid`, `hl_volume_ctx`, `taker_ratio_binance`, `long_short_ratio_binance`. All strictly under `attention/`, never under `perp/` or `perp_positioning`.
  - Owner switches & launcher: `dataset_registry.py` (`attention_perp_oi`, `attention_dex_activity`, both `enabled=False`), `api/scripts/social_gate.py --system <id>` (toggle + approved `sources.json` `collect` scope), `deploy/run-attention-refresh.ps1` runs `perp_oi` and `dex_activity` after `close_archive` and before `reddit` (independent of `mysite_collector`), `api/analytics/attention/sources.py` adds two `helper` rows (`perp_oi`, `dex_activity`).
