# Pair Trading daily unlock and supply archive

Phase 06 Stage 1. One run a day of `api/scripts/pair_trading_archive_supply.py` keeps a dated, never-rewritten copy of:

- `curated-unlock-schedules`: the reviewed unlock-schedule files in `api/data/pair_trading/unlock_schedules/` (exact bytes), a manifest (status, review state, effective or not) and the eligible coin list. No network.
- `coingecko-supply`: circulating, maximum and total supply per coin from the newest CoinGecko markets snapshot the Pair Trading collector stored in the last 24 hours. The one-shot never calls CoinGecko itself; the collector's hourly job does.
- `xrpl-escrow`: Ripple's escrows read from `xrplcluster.com` and compared with the curated XRP schedule (only once the XRP entry is approved).
- `unlock-page-watch`: whether each project page cited by an approved entry changed (status, ETag, Last-Modified, a hash of the page). No page is kept.

## Where the archive lives

`<cache root>\pair_trading\supply\archive\<source>\<YYYY-MM-DD>\`, where the cache root is `CacheRoot` from the my_site config (else `api\data\cache`). The archive is not in git (the cache folder is ignored) and it cannot be rebuilt: a day that was not archived is lost. Put the whole cache root in your backup.

A day without a run is a gap, never filled from a neighbouring day. To list gaps:

    uv run --project api python -c "from datetime import date; from api.data.pair_trading import supply_archive as a; print(a.gaps('curated-unlock-schedules', date.today()))"

To print the open review items (changed project pages, XRPL differences; reads the archive only, no network):

    uv run --project api python api/scripts/pair_trading_archive_supply.py --review

## CoinGecko Demo key

The collector reads the free Demo key from the Windows user environment variable `PAIR_TRADING_COINGECKO_DEMO_KEY`. Its value never goes into a file, a log or a chat. Set it once as a user variable so scheduled tasks inherit it (open a new shell afterwards):

    setx PAIR_TRADING_COINGECKO_DEMO_KEY "<your key>"

The archive one-shot does not use the key; without it the collector stores no snapshot and the supply member records "no row-1 snapshot within 24 h" with the collector's reason (`Demo key missing`).

## Encryption (DPAPI) and backups

Every CoinGecko-derived file (the collector's hourly row-1 store, the row-4 coin profiles and every `coingecko-supply\<date>\supply_inputs.json` archive member) is encrypted with Windows DPAPI for your Windows user. It decrypts only under that user's profile on this PC. A backup restores readably only together with that profile (its DPAPI keys under `%APPDATA%\Microsoft\Protect`) and your password. A forced password reset, a new Windows user or a new PC leaves these files unreadable: they read `stored CoinGecko file unreadable`, and the dated supply archive cannot be fetched again. The curated, XRPL and page-watch members are not CoinGecko data and are not encrypted.

The archive task, the collector and the API must run as the same Windows user.

## Running it

Until the merge (owner O-18) the one-shot runs only by hand from the Stage 1 worktree on the pilot cache root. After the merge (step S1-H7, owner only): `start-pair-archive.ps1 -DryRun` (prints the code root, the cache root, whether the key variable is set, and the command), then `register-archive-task.ps1` registers `mysite-pair-archive` daily at 12:00 local time with "run as soon as possible after a missed start", as the current user, without elevation.

Both scripts take optional `-RepoRoot <code checkout>` and `-CacheRoot <cache root>` (go-live B-h), resolved like the collector's (README-collector.md): the parameter, else `CacheRoot` / `<DataRoot>\cache` in the config, else (cache only) an inherited `SCREENER_CACHE_ROOT` / `SCREENER_DATA_ROOT\cache`, else `api\data\cache` under the config's `RepoRoot`. Register the archive task with the same `-RepoRoot` and `-CacheRoot` as the collector task (and keep `mysite-pair-archive` managed via `deploy\pair-trading\register-archive-task.ps1`, separate from `deploy\register-tasks.ps1`).

The deployed checkout is pinned and not pulled automatically: a change to a curated file reaches the archive on the first run after the code the task runs from contains it.

Exit codes: 0 done; 1 nothing written; 2 written with flagged items (invalid entry, no recent CoinGecko snapshot, refused, failed or robots-disallowed page, incomplete XRPL read); 3 a required source not approved. Refused, failed and robots-disallowed pages are also counted in the page watcher's status reason (for example "2 refused, 1 robots-disallowed"), so a page that keeps blocking the watcher stays visible.
