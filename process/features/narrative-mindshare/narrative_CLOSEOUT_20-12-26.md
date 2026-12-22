# Narrative section: close-out (20-12-26)

Status: **code complete; live fixes in this PR; owner steps below still open.** The section counts as finished
once this PR is merged, the PC has synced, the live check at the end passes, and the owner steps are done.

## What was built

| Program | PRs | Merged |
|---|---|---|
| Zero-cost pipeline P0 (guards, store, evidence) | #297 | yes |
| P1a perp OI + DEX activity, P1b Telegram + news voices, P1c DefiLlama DEX volume context | #300, #303, #306, #310, #311 | yes |
| P2 keyed sources (GitHub, YouTube, Farcaster, TikTok) | #312 | yes |
| P3+P4 v4 weights, shadow profiles, Mindshare v2, readiness | #314 | yes |
| P5 weekly offline calibration, trial register, read-out | #316 (merge `1d667c83`) | yes |
| Live fixes found on 19-20 Dec (this file, next section) | this PR | open |

Task folder: `active/narrative-zero-cost-pipeline_08-12-26/` (PLAN/REF/REPORT for P0-P5).

## Live fixes in this PR

Found by the site-wide health check (19-12) and the live status files on the PC (20-12), each confirmed against the
live APIs:

1. `narrative_proxies` was `warning: partial_narrative_source` every night since 11 Dec: the `infrastructure`
   narrative had no coins in the deprecated curated map that `exchange_attention` reads. The map now adds every
   enabled narratives.json coin the curated map lacks (first category wins).
2. `attention_discovery` never had a clean run (281 in a row): Kraken answers `Invalid asset pair` for HTX and
   DefiLlama answers HTTP 500 for chains it has no data for (Bittensor EVM fees; CosmosHub and Litecoin DEX volume).
   These are now facts ("not listed", "no protocol", no DEX data), not failures. A 5xx on a coin with stored history
   is still an error, and DEX-volume errors now name the coin in the status file.
3. Telegram and DEX volume stayed `bootstrapping` after being switched on: the nine PC-run attention datasets have no
   supervisor handler. The supervisor now mirrors them every 5 minutes from the newest stored day.
4. P5 review recheck (pushed onto #316 before merge): grid cells now apply their `k` and `b_min` on days scored
   under older weights versions.

## Owner steps still open (from the P3P4/P5 reports)

1. `api/scripts/propose_list_change.py --initial youtube`, then `--initial farcaster`; approve the 3 Telegram cards.
2. Keys via `deploy\set-stream-keys.ps1 -Source github|youtube|neynar|monid`, approve the 4 pending terms rows, then
   switch the sources on in `state/system_toggles.json` (save **without** a UTF-8 BOM).
3. On 20-12 the toggles file switches on only `attention_telegram_channels` and `attention_dex_volume_ctx`.
   `attention_perp_oi`, `attention_dex_activity` (P1a) and `attention_news_gov` (P1b) are still off. Switch them on
   if they should collect.
4. Run `web/e2e/narrative.spec.ts` on the PC (Mindshare v2 at 375/768/1280 px).
5. First calibration read-out after 18-01-27 (diagnostics only until T_eff >= 26 per horizon). The first Sunday run
   on main is 27-12.
6. v3 to v4 switch: a later owner PR, only when v4 readiness is good.

## Known limits

- With the calibration feature (`rising/covered + trigger`), `trigger_pct` only changes a cell's ranking for coins
  that miss the trigger for another reason (no early source rising, or low coverage).
- Calibration scoring reads breadth per coin-day from the store; it is cached per run, and run time grows with
  history (a few minutes once a year of snapshots exists).
